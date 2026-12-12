"""本 1 冊のトレースの API（#349）：仕事の単位（章の 1 試行など）の一覧と、単位 1 つのスパン。"""

import asyncio
from concurrent.futures import ThreadPoolExecutor

from support import FakeAgent, book_registry

from textbook_creator.entrypoints.bootstrap import open_book
from textbook_creator.workflow.runtime import Runner, RunnerSettings

ERROR = {"location": "1.1", "problem": "数が違う", "reason": "資料では 3", "fix": "3 にする"}


def run_book(library, registry, book_id="trace-book", name="トレースの本") -> tuple[str, str]:
    """章 2 つの実行を 1 つ置く。ch01 は周 1 で不合格、周 2 で合格。"""
    book = library.create(name, book_id=book_id)
    registry.gate_script.extend(["failed", "passed"])
    agent = FakeAgent({"writer": ["done", "done", "done"]})
    settings = RunnerSettings(
        runs_dir=book.paths.runs_dir, trace_context_keys=("chapter_id", "attempt", "round")
    )
    runner = Runner(registry, book.root, settings, agent_executor=agent)
    with ThreadPoolExecutor(1) as pool:
        report = pool.submit(asyncio.run, runner.start("book", {"attempt": 1})).result()
    services = open_book(book.root)
    services.chapter_rounds.save_round_file(
        "ch01", 1, 1, "content", {"passed": False, "errors": [ERROR]}
    )
    services.chapter_rounds.save_round_file("ch01", 1, 2, "content", {"passed": True})
    return book.id, report.run_id


def test_list_the_attempts_newest_first_with_their_result(client, library, registry):
    book_id, run_id = run_book(library, registry)
    page = client.get(f"/api/v1/books/{book_id}/traces").json()
    items = page["items"]
    assert [item["chapter_id"] for item in items] == ["ch02", "ch01"]
    first = items[1]
    assert first["unit"] == "chapter" and first["label"] == "ch01 の試行 1"
    assert first["attempt"] == 1 and first["rounds"] == 2
    assert first["result"] == "passed" and first["roles"] == ["writer"]
    assert first["run_id"] == run_id and first["span_count"] > 3
    assert first["book_id"] == book_id and first["book_name"] == "トレースの本"
    assert page["next_cursor"] is None


def test_filter_attempts_by_chapter_role_result_and_dates(client, library, registry):
    book_id, _ = run_book(library, registry)
    base = f"/api/v1/books/{book_id}/traces"
    only = client.get(base, params={"chapter_id": "ch01"}).json()["items"]
    assert [item["chapter_id"] for item in only] == ["ch01"]
    assert client.get(base, params={"role": "content_reviewer"}).json()["items"] == []
    assert client.get(base, params={"result": "failed"}).json()["items"] == []
    assert len(client.get(base, params={"since": "2000-01-01"}).json()["items"]) == 2
    assert client.get(base, params={"until": "2000-01-01"}).json()["items"] == []
    assert client.get(base, params={"until": "0"}).status_code == 422  # 数は日付にしない
    paged = client.get(base, params={"limit": 1}).json()
    assert len(paged["items"]) == 1 and paged["next_cursor"]
    rest = client.get(base, params={"limit": 1, "cursor": paged["next_cursor"]}).json()
    assert [item["chapter_id"] for item in rest["items"]] == ["ch01"]


def test_open_one_attempt_with_its_spans_and_gate_findings(client, library, registry):
    book_id, _ = run_book(library, registry)
    items = client.get(f"/api/v1/books/{book_id}/traces").json()["items"]
    unit_id = items[1]["id"]
    detail = client.get(f"/api/v1/books/{book_id}/traces/{unit_id}").json()
    assert detail["trace"]["id"] == unit_id
    names = [span["name"] for span in detail["spans"]]
    assert names[0] == "invoke_workflow chapter" and names.count("invoke_agent writer") == 2
    assert [(item["round"], item["content"]["passed"]) for item in detail["rounds"]] == [
        (1, False),
        (2, True),
    ]
    assert detail["rounds"][0]["content"]["errors"][0]["problem"] == "数が違う"


def test_unknown_attempt_is_404(client, library, registry):
    book_id, _ = run_book(library, registry)
    answer = client.get(f"/api/v1/books/{book_id}/traces/ffffffffffffffff")
    assert answer.status_code == 404 and answer.json()["code"] == "trace_missing"


def test_list_attempts_across_books_newest_first(client, library, registry):
    """本を選ばなければ、全部の本の仕事の単位を新しく始めた順に並べる（#380）。"""
    first_book, _ = run_book(library, registry, "first-book", "一冊め")
    # 章の残りは登録の中に持つので、2 冊めは新しい登録で動かす
    second_book, _ = run_book(library, book_registry(), "second-book", "二冊め")
    items = client.get("/api/v1/traces").json()["items"]
    assert [(item["book_id"], item["chapter_id"]) for item in items] == [
        (second_book, "ch02"),
        (second_book, "ch01"),
        (first_book, "ch02"),
        (first_book, "ch01"),
    ]
    assert items[0]["book_name"] == "二冊め"
    only = client.get("/api/v1/traces", params={"chapter_id": "ch01"}).json()["items"]
    assert [item["book_id"] for item in only] == [second_book, first_book]
    paged = client.get("/api/v1/traces", params={"limit": 3}).json()
    assert len(paged["items"]) == 3 and paged["next_cursor"]
    rest = client.get("/api/v1/traces", params={"limit": 3, "cursor": paged["next_cursor"]})
    assert [(item["book_id"], item["chapter_id"]) for item in rest.json()["items"]] == [
        (first_book, "ch01")
    ]
