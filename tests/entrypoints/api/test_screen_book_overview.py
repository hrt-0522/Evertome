"""本の概要（ハブ）：あなたの番とループの図（#358、docs/design/ui.md 5・6 節）。"""

from book_fixtures import REQUIREMENTS, write_two_chapter_book

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import open_book

from .conftest import needs_chromium

pytestmark = needs_chromium


def phase_states(page) -> dict[str, str]:
    phases = page.get_by_role("list", name="フェーズ")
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
    # 実行と修正の中の輪は、文でも読める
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
    page.get_by_text("仕上げました。ここからは修正のフェーズです。").wait_for()
    states = phase_states(page)
    assert states["requirements"] == "done"
    assert states["write"] == "done"
    assert states["finish"] == "done"
    assert states["revise"] in {"next", "later"}  # 修正は終わらないので「済み」にしない
    yours = page.get_by_role("region", name="あなたの番")
    assert yours.locator("[data-your-turn=requirements]").count() == 0
