"""本の Overview：フェーズの帯・数字の欄・あなたの番・たたんだループの図（#358・#513）。"""

from book_fixtures import REQUIREMENTS, write_two_chapter_book

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.progress import ProgressStore
from evertome.generation.domain.book import ChapterProgress, Progress

from .conftest import needs_chromium
from .test_screen_narrow_and_axe import axe_violations

pytestmark = needs_chromium


def phase_states(page) -> dict[str, str]:
    phases = page.get_by_role("list", name="フェーズ", exact=True)
    phases.wait_for()
    return phases.evaluate(
        "(list) => Object.fromEntries([...list.querySelectorAll('[data-phase]')]"
        ".map((item) => [item.dataset.phase, item.dataset.state]))"
    )


def test_a_new_book_asks_you_for_the_requirements(page, server, library):
    book = library.create("新しい本", simulate=True, book_id="new-book")
    page.goto(f"{server.url}/books/{book.id}")
    yours = page.get_by_role("region", name="あなたの番")
    yours.locator("[data-your-turn=requirements]").wait_for()
    # テストの環境ではエージェントのログインを入れていないので、それもあなたの番。
    # ログインの行は本の概要とは別の問い合わせが届いてから足されるので、待ってから数える（#530）
    yours.locator("[data-your-turn=login]").wait_for()
    assert yours.locator("[data-your-turn=login]").count() == 1
    assert phase_states(page) == {
        "requirements": "yours",
        "plan": "later",
        "write": "later",
        "finish": "later",
        "revise": "later",
    }
    # 数字の欄：章・あなたの番・初回合格率・この本の費用（まだ章がないので章は 0）
    kpis = page.get_by_role("region", name="この本の数字")
    for label in ("章", "あなたの番", "初回合格率", "この本の費用"):
        kpis.get_by_text(label, exact=True).wait_for()
    # 詳しいループの図はたたんであり、開くと実行と修正の中の輪が文でも読める
    page.get_by_text("ループの詳しい図").click()
    page.get_by_role("list", name="実行の中の輪").get_by_text("確かめる役").wait_for()
    page.get_by_role("list", name="修正の中の輪").get_by_text("振り分け役").wait_for()

    yours.locator("[data-your-turn=requirements]").get_by_role("link").click()
    page.wait_for_url(f"**/books/{book.id}/requirements")


def test_a_finished_book_moves_on_to_revisions(page, server, library):
    book = library.create("仕上げた本", simulate=True, book_id="finished-book")
    open_book(book.root).intake.commit(REQUIREMENTS)
    write_two_chapter_book(book.root)
    write_json_atomic(book.paths.finish_state_path, {"status": "completed"})
    page.goto(f"{server.url}/books/{book.id}")
    states = phase_states(page)
    assert states["requirements"] == "done"
    assert states["write"] == "done"
    assert states["finish"] == "done"
    assert states["revise"] in {"next", "later"}  # 修正は終わらないので「済み」にしない
    yours = page.get_by_role("region", name="あなたの番")
    assert yours.locator("[data-your-turn=requirements]").count() == 0
    # 配布の欄は、まだ出していないと書く
    page.get_by_role("region", name="配布").get_by_text("まだ出していません").wait_for()
    page.get_by_text("ループの詳しい図").click()
    page.get_by_text("仕上げました。ここからは修正のフェーズです。").wait_for()


def test_numbers_and_chapters_show_how_writing_is_going(page, server, library):
    book = library.create("書いている本", simulate=True, book_id="writing-book")
    open_book(book.root).intake.commit(REQUIREMENTS)
    write_two_chapter_book(book.root)

    def chapter(chapter_id: str, title: str, **fields) -> ChapterProgress:
        return ChapterProgress(id=chapter_id, title=title, part_id="p1", plan_digest="", **fields)

    ProgressStore(book.paths).save_progress(
        Progress(
            design_version="v001",
            chapters=[
                chapter("ch01", "はじめに", status="passed", attempts=1),
                chapter("ch02", "数の話", status="passed", attempts=2),
                chapter("ch03", "監視", status="needs_human", attempts=2, note="出典が足りない"),
                chapter("ch04", "まとめ"),
            ],
        )
    )
    page.goto(f"{server.url}/books/{book.id}")
    kpis = page.get_by_role("region", name="この本の数字")
    kpis.get_by_text("2 / 4 合格").wait_for()
    kpis.get_by_text("脇に置いた 1・書いている 0・これから 1").wait_for()
    kpis.get_by_text("50%").wait_for()  # 合格 2 章のうち 1 回で通ったのは 1 章

    # 脇に置いた章を先に、最近合格した章、これからの章の順
    rows = page.get_by_role("region", name="章の様子").locator("[data-chapter-row]")
    rows.first.wait_for()
    kinds = rows.evaluate_all("(items) => items.map((item) => item.dataset.chapterRow)")
    assert kinds == ["setAside", "passed", "passed", "todo"]
    assert axe_violations(page) == []
    page.get_by_role("region", name="章の様子").get_by_text("出典が足りない").wait_for()
    page.get_by_role("region", name="章の様子").get_by_role("link", name="監視").click()
    page.wait_for_url(f"**/books/{book.id}/chapters/ch03**")
