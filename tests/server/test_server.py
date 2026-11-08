import time

import pytest
from fastapi.testclient import TestClient

from textbook_creator.book.library import Library
from textbook_creator.server.security import RequestGuard
from textbook_creator.server.server import create_app
from textbook_creator.server.supervisor import Supervisor

TOKEN = "test-token"
HEADERS = {"X-Textbook-Token": TOKEN, "Origin": "http://127.0.0.1:8765"}


@pytest.fixture
def library(tmp_path) -> Library:
    return Library(tmp_path / "books")


@pytest.fixture
def client(library) -> TestClient:
    app = create_app(
        library,
        Supervisor(library),
        RequestGuard(8765, TOKEN, extra_hosts=("testserver",)),
        poll_seconds=0.05,
        supervise=False,
    )
    return TestClient(app)


def wait_until(predicate, timeout=90.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.3)
    raise AssertionError("時間内に終わりませんでした")


def test_new_book_dialog_create_then_plan_to_the_design(client, library):
    created = client.post(
        "/api/books", json={"name": "DevOps 入門", "simulate": True}, headers=HEADERS
    )
    assert created.status_code == 200, created.text
    book_id = created.json()["book"]["id"]
    assert book_id == "DevOps_入門"
    assert (library.books_dir / book_id / "book.json").exists()
    assert client.get("/api/books").json()[0]["status"]["desired"] == "idle"

    base = f"/api/books/{book_id}"
    state = client.get(f"{base}/intake").json()
    assert state["conversation"][0]["role"] == "agent"

    def answer(answers, text=""):
        response = client.post(
            f"{base}/intake/answer", json={"answers": answers, "text": text}, headers=HEADERS
        )
        assert response.status_code == 200, response.text
        return wait_until(
            lambda: (s := client.get(f"{base}/intake").json()) and not s["busy"] and s
        )

    state = answer({}, "DevOps を本番で回したいエンジニア向けの本")
    for _ in range(15):
        if state["can_commit"]:
            break
        question = state["pending_questions"][0]
        if question["kind"] == "multiple":
            value = question["options"][:3]
        elif question["options"]:
            value = question["options"][0]
        else:
            value = "なし"
        state = answer({question["id"]: value})
    assert state["can_commit"], state["problems"]

    committed = client.post(f"{base}/intake/commit", headers=HEADERS)
    assert committed.status_code == 200, committed.text
    assert committed.json()["version"]["number"] == 1

    run = wait_until(
        lambda: (
            (runs := client.get(f"{base}/runs").json())
            and runs[0]["status"] == "completed"
            and runs[0]
        )
    )
    assert run["outcome"] == "planned"
    titles = [d["title"] for d in client.get(f"{base}/documents").json()]
    assert titles == ["設計書", "決めきれなかったこと", "計画レビュー"]
    assert (library.books_dir / book_id / "design" / "v001.json").exists()

    # 次の Start で実行が始まる（計画のプロセスが終わるのを待ってから押す）
    status = wait_until(lambda: (s := client.get(base).json()["status"]) and not s["alive"] and s)
    assert (status["graph"], status["next_graph"]) == ("plan", "write")
    assert status["next_graph_label"] == "実行"
    started = client.post(f"{base}/start", json={}, headers=HEADERS)
    assert started.json()["graph"] == "write"
    run = wait_until(
        lambda: (
            (runs := client.get(f"{base}/runs").json())
            and runs[0]["graph"] == "write"
            and runs[0]["status"] == "completed"
            and runs[0]
        ),
        timeout=240,
    )
    assert run["outcome"] == "written"
    writing = client.get(base).json()["writing"]
    assert writing["counts"] == {"todo": 0, "passed": 4, "needs_human": 0}
    assert writing["site"] and writing["conflicts"]

    # 書き出した本を開ける。site/ の外は見せない
    assert "第 1 章" in client.get(f"/books/{book_id}/site/chapters/ch01.html").text
    assert client.get(f"/books/{book_id}/site/").status_code == 200
    assert client.get(f"/books/{book_id}/site/..%2Fbook.json").status_code == 404
    assert client.get(f"/books/{book_id}/site/nothing.html").status_code == 404


def test_same_name_is_refused(client):
    assert client.post("/api/books", json={"name": "本"}, headers=HEADERS).status_code == 200
    assert client.post("/api/books", json={"name": "本"}, headers=HEADERS).status_code == 409
    assert client.post("/api/books", json={"name": " "}, headers=HEADERS).status_code == 400


def test_operations_need_the_page_token_and_origin(client, library):
    book_id = client.post("/api/books", json={"name": "本"}, headers=HEADERS).json()["book"]["id"]
    missing = client.post(f"/api/books/{book_id}/start")
    assert missing.status_code == 403
    assert missing.headers["X-Textbook-Token-Problem"] == "missing"
    assert "付いていません" in missing.json()["detail"]
    # サーバーを起動し直すと変わるトークン（古いトークン）は、違うと言って断る
    stale = {"X-Textbook-Token": "old-token", "Origin": "http://127.0.0.1:8765"}
    mismatched = client.post(f"/api/books/{book_id}/start", headers=stale)
    assert mismatched.status_code == 403
    assert mismatched.headers["X-Textbook-Token-Problem"] == "mismatch"
    assert "今のサーバーのトークンと違います" in mismatched.json()["detail"]
    assert client.get("/api/token").json()["token"] == TOKEN
    evil = {"X-Textbook-Token": TOKEN, "Origin": "https://evil.example"}
    assert client.post(f"/api/books/{book_id}/start", headers=evil).status_code == 403
    assert client.post("/api/books", json={"name": "x"}).status_code == 403
    assert client.post(f"/api/books/{book_id}/stop", headers=HEADERS).status_code == 200
    assert (library.books_dir / book_id / "runs" / "STOP").exists()


def test_other_host_names_are_refused(client):
    response = client.get("/api/books", headers={"Host": "evil.example:8765"})
    assert response.status_code == 421


def test_unknown_or_escaping_book_ids_are_404(client):
    assert client.get("/api/books/nothing").status_code == 404
    assert client.get("/api/books/..%2F..%2Fetc").status_code == 404


def test_index_carries_the_token(client):
    html = client.get("/").text
    assert TOKEN in html or "ビルドされていません" in html
