"""章の一覧と章 1 つの詳細の API（#359）。章を本の言葉で探して開くため。"""

from book_fixtures import write_two_chapter_book

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.progress import ProgressStore
from evertome.generation.application.revisions import add_human_revision
from evertome.generation.domain.book import ChapterProgress, Progress

ERROR = {"location": "1.1", "problem": "数が違う", "reason": "資料では 3", "fix": "3 にする"}


def make_book(library, count: int = 3) -> str:
    book = library.create("章の本", book_id="chapter-book")
    write_two_chapter_book(book.root)
    statuses = ["passed", "needs_human", "todo"]
    chapters = [
        ChapterProgress(
            id=f"ch{number:02d}",
            title=f"第 {number} 章",
            part_id="p1",
            plan_digest="",
            status=statuses[(number - 1) % 3],
            attempts=(number - 1) % 3,
            note="合格" if number % 3 == 1 else "",
        )
        for number in range(1, count + 1)
    ]
    chapters[2].waiting_for = ["icons"]
    ProgressStore(book.paths).save_progress(Progress(design_version="v001", chapters=chapters))
    return book.id


def test_list_chapters_in_the_book_order_with_their_state(client, library):
    book_id = make_book(library)
    page = client.get(f"/api/v1/books/{book_id}/chapters").json()
    assert [item["id"] for item in page["items"]] == ["ch01", "ch02", "ch03"]
    first = page["items"][0]
    assert first["status"] == "passed" and first["status_label"] == "合格"
    assert page["items"][2]["status_label"] == "素材待ち"
    assert page["counts"] == {"passed": 1, "needs_human": 1, "todo": 1, "waiting": 1}
    assert page["next_cursor"] is None


def test_filter_chapters_by_state_attempts_and_words(client, library):
    book_id = make_book(library, count=6)
    base = f"/api/v1/books/{book_id}/chapters"
    needs = client.get(base, params={"status": "needs_human"}).json()["items"]
    assert [item["id"] for item in needs] == ["ch02", "ch05"]
    waiting = client.get(base, params={"status": "waiting"}).json()["items"]
    assert [item["id"] for item in waiting] == ["ch03"]
    retried = client.get(base, params={"min_attempts": 2}).json()["items"]
    assert [item["id"] for item in retried] == ["ch03", "ch06"]
    found = client.get(base, params={"q": "第 4"}).json()["items"]
    assert [item["id"] for item in found] == ["ch04"]
    # 数は絞り込みによらず本の全部
    assert client.get(base, params={"status": "passed"}).json()["counts"]["passed"] == 2


def test_chapters_are_paged_on_the_server(client, library):
    book_id = make_book(library, count=5)
    base = f"/api/v1/books/{book_id}/chapters"
    first = client.get(base, params={"limit": 2}).json()
    assert [item["id"] for item in first["items"]] == ["ch01", "ch02"]
    second = client.get(base, params={"limit": 2, "cursor": first["next_cursor"]}).json()
    assert [item["id"] for item in second["items"]] == ["ch03", "ch04"]


def test_a_book_without_progress_has_no_chapters(client, library):
    book = library.create("まだの本")
    page = client.get(f"/api/v1/books/{book.id}/chapters").json()
    assert page["items"] == []
    assert page["counts"] == {"passed": 0, "needs_human": 0, "todo": 0, "waiting": 0}


def test_chapter_detail_has_the_rounds_and_the_revisions(client, library):
    book_id = make_book(library)
    services = open_book(library.get(book_id).root)
    rounds = services.chapter_rounds
    rounds.save_round_file("ch02", 1, 1, "writer", {"summary": "書いた"})
    rounds.save_round_file("ch02", 1, 1, "content", {"passed": False, "errors": [ERROR]})
    rounds.save_round_file("ch02", 1, 1, "citations", {"passed": True, "errors": []})
    rounds.save_round_file("ch02", 1, 2, "content", {"passed": True, "errors": []})
    add_human_revision(services, ["ch02"], "言い回しを直す", request="", location="")
    add_human_revision(services, ["ch01"], "ほかの章", request="", location="")

    detail = client.get(f"/api/v1/books/{book_id}/chapters/ch02").json()
    assert detail["chapter"]["id"] == "ch02"
    assert detail["chapter"]["status"] == "needs_human"
    assert [(item["attempt"], item["round"]) for item in detail["rounds"]] == [(1, 1), (1, 2)]
    first = detail["rounds"][0]
    assert first["writer_summary"] == "書いた"
    assert first["content"]["passed"] is False
    assert first["content"]["errors"][0]["problem"] == "数が違う"
    assert first["citations"]["passed"] is True
    assert first["verify"] is None
    assert detail["rounds"][1]["citations"] is None  # まだ判定がない
    assert [item["problem"] for item in detail["revisions"]] == ["言い回しを直す"]
    assert detail["chapter"]["page"] is False  # 書き出したページはまだない


def test_unknown_chapter_is_404(client, library):
    book_id = make_book(library)
    response = client.get(f"/api/v1/books/{book_id}/chapters/ch99")
    assert response.status_code == 404
    assert response.json()["code"] == "chapter_missing"
