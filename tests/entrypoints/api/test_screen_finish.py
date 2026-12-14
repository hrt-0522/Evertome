"""仕上げのページ：報告を読むだけ。人に返さないので、完成にする・章を戻すボタンはない（#41）。"""

from book_fixtures import write_two_chapter_book

from evertome.common.files import write_json_atomic
from evertome.generation.adapters.storage.progress import ProgressStore
from evertome.generation.domain.book import ChapterProgress, Progress

from .conftest import needs_chromium

pytestmark = needs_chromium

REPORT = {
    "created_at": "2026-11-18T00:00:00+00:00",
    "reviews": [],
    "automatic": [],
    "finisher": {},
    "human": [
        {
            "kind": "食い違い",
            "pages": ["ch01", "ch02"],
            "location": "1.1 と 2.1",
            "problem": "用語の定義が章で違う",
            "fix": "1.1 にそろえる",
            "review": "p1-text",
        }
    ],
    "human_items": ["r0001"],
    "check_items": [],
    "ledger_candidates": 0,
    "ledger": {},
    "checks": {"problems": []},
    "diff": "finish/changes.diff",
    "needs_human_chapters": [],
    "assumptions": [],
    "ledger_conflicts": "",
    "limitations": [],
}


def finished_book(library):
    book = library.create("仕上げた本", simulate=True)
    write_two_chapter_book(book.root)
    ProgressStore(book.paths).save_progress(
        Progress(
            design_version="v001",
            chapters=[
                ChapterProgress(
                    id=chapter_id, title="", part_id="p1", plan_digest="", status="passed"
                )
                for chapter_id in ("ch01", "ch02")
            ],
        )
    )
    write_json_atomic(book.paths.finish_report_path, REPORT)
    write_json_atomic(book.paths.finish_state_path, {"status": "completed"})
    return book


def test_finish_page_has_no_human_decision(page, server, library):
    book = finished_book(library)
    page.goto(f"{server.url}/books/{book.id}/finish")
    page.get_by_text("用語の定義が章で違う").wait_for()
    assert page.get_by_role("button", name="完成にする").count() == 0
    assert page.get_by_text("章を実行に戻す").count() == 0
    assert page.get_by_text("あなたが決めること").count() == 0
    # 判断の要る指摘は修正の項目にしたことと、修正のページへの道を出す
    assert page.get_by_role("link", name="修正の一覧を開く").count() == 1


def test_book_page_says_the_book_is_in_the_revise_phase(page, server, library):
    book = finished_book(library)
    page.goto(f"{server.url}/books/{book.id}")
    page.get_by_role("list", name="フェーズ", exact=True).locator(
        "[data-phase=finish][data-state=done]"
    ).wait_for()
    page.get_by_text("ループの詳しい図").click()  # 詳しい図はたたんである（#513）
    page.get_by_text("仕上げました。ここからは修正のフェーズです。").wait_for()
    assert page.get_by_text("完成にしました").count() == 0
