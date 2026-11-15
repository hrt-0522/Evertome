"""仕上げの確認の API：報告を読む・完成にする・章を実行に戻す。"""

from book_fixtures import write_two_chapter_book

from textbook_creator.adapters.storage.progress import WriteStore
from textbook_creator.common.files import write_json_atomic
from textbook_creator.domain.book import ChapterProgress, Progress
from textbook_creator.entrypoints.bootstrap import open_book


def make_book(library) -> str:
    book = library.create("仕上げの本")
    write_two_chapter_book(book.root)
    WriteStore(book.paths).save_progress(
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


def test_complete_needs_a_report_then_marks_the_book_completed(client, library, headers):
    book_id = make_book(library)
    base = f"/api/books/{book_id}/finish"
    assert client.get(base).json()["report"] is None
    assert client.post(f"{base}/complete", json={"note": ""}, headers=headers).status_code == 400

    paths = library.get(book_id).paths
    write_json_atomic(paths.finish_report_path, {"reviews": []})
    open_book(paths.root).finish.mark_awaiting()
    assert (
        client.get(f"/api/books/{book_id}").json()["finish"]["state"]["status"] == "awaiting_human"
    )
    done = client.post(f"{base}/complete", json={"note": "通して読んだ"}, headers=headers)
    assert done.status_code == 200, done.text
    assert done.json()["state"]["status"] == "completed"


def test_reopen_sends_chapters_back_to_the_execution_phase(client, library, headers):
    book_id = make_book(library)
    base = f"/api/books/{book_id}/finish"
    paths = library.get(book_id).paths
    open_book(paths.root).finish.mark_awaiting()
    refused = client.post(
        f"{base}/reopen", json={"chapters": ["ch02"], "reason": ""}, headers=headers
    )
    assert refused.status_code == 400
    reopened = client.post(
        f"{base}/reopen", json={"chapters": ["ch02"], "reason": "定義をそろえる"}, headers=headers
    )
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["state"] == {}
    assert WriteStore(paths).progress().find("ch02").status == "todo"
    assert (
        client.post(f"{base}/reopen", json={"chapters": ["ch01"], "reason": "x"}).status_code == 403
    )
