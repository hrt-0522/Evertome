"""仕上げの API：報告を読むだけ。

仕上げは人に返さないので、完成にする・章を戻す操作はない（#41）。
"""

from book_fixtures import write_two_chapter_book

from textbook_creator.adapters.storage.progress import ProgressStore
from textbook_creator.common.files import write_json_atomic
from textbook_creator.domain.book import ChapterProgress, Progress


def make_book(library) -> str:
    book = library.create("仕上げの本")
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
    return book.id


def test_finish_shows_the_report_after_the_finish_run(client, library):
    book_id = make_book(library)
    base = f"/api/v1/books/{book_id}/finish"
    assert client.get(base).json()["report"] is None

    paths = library.get(book_id).paths
    write_json_atomic(paths.finish_report_path, {"reviews": []})
    write_json_atomic(paths.finish_state_path, {"status": "completed"})
    shown = client.get(base).json()
    assert shown["report"] == {"reviews": []}
    assert shown["state"]["status"] == "completed"
    assert client.get(f"/api/v1/books/{book_id}").json()["status"]["next_graph"] == "revise"


def test_complete_and_reopen_are_gone(client, library, headers):
    book_id = make_book(library)
    base = f"/api/v1/books/{book_id}/finish"
    assert client.post(f"{base}/complete", json={"note": ""}, headers=headers).status_code in (
        404,
        405,
    )
    gone = client.post(
        f"{base}/reopen", json={"chapters": ["ch02"], "reason": "x"}, headers=headers
    )
    assert gone.status_code in (404, 405)
    assert ProgressStore(library.get(book_id).paths).progress().find("ch02").status == "passed"
