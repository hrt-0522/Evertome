import time

TOKEN = "test-token"
HEADERS = {"X-Textbook-Token": TOKEN, "Origin": "http://127.0.0.1:8765"}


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
        "/api/v1/books",
        json={"name": "DevOps 入門", "slug": "devops", "simulate": True},
        headers=HEADERS,
    )
    assert created.status_code == 201, created.text
    book_id = created.json()["book"]["id"]
    assert created.headers["Location"] == f"/api/v1/books/{book_id}"
    assert book_id == "devops"  # フォルダ名は題ではなく英語の名前（#207）
    assert (library.books_dir / book_id / "book.json").exists()
    assert client.get("/api/v1/books").json()["items"][0]["status"]["desired"] == "idle"

    base = f"/api/v1/books/{book_id}"
    state = client.get(f"{base}/intake").json()
    assert state["conversation"][0]["role"] == "agent"

    def answer(answers, text=""):
        response = client.post(
            f"{base}/intake/turns", json={"answers": answers, "text": text}, headers=HEADERS
        )
        assert response.status_code == 202, response.text
        job_url = response.headers["Location"]  # 受け付けた仕事（#149）
        assert response.json()["kind"] == "intake_turn"
        wait_until(lambda: client.get(job_url).json()["state"] == "succeeded")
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

    with_etag = {**HEADERS, "If-Match": state["draft_etag"]}
    committed = client.post(f"{base}/intake:commit", headers=with_etag)
    assert committed.status_code == 200, committed.text
    assert committed.json()["version"]["number"] == 1
    # 要件書の確定は、本のバージョンの記録に残る
    # （#86。記録がまだない本なので、それまでの本と一緒に）
    first = client.get(f"{base}/versions").json()["items"][-1]
    assert first["message"] == (
        "これまでの本をバージョンの記録に入れる（要件書のバージョン 1 を確定する）"
    )

    run = wait_until(
        lambda: (
            (runs := client.get(f"{base}/runs").json()["items"])
            and runs[0]["status"] == "completed"
            and runs[0]
        )
    )
    assert run["outcome"] == "planned"
    titles = [d["title"] for d in client.get(f"{base}/documents").json()["items"]]
    assert titles == ["設計書", "決めきれなかったこと", "計画レビュー"]
    assert (library.books_dir / book_id / "design" / "v001.json").exists()

    # 次の Start で実行が始まる（計画のプロセスが終わるのを待ってから押す）
    status = wait_until(lambda: (s := client.get(base).json()["status"]) and not s["alive"] and s)
    assert (status["graph"], status["next_graph"]) == ("plan", "write")
    assert status["next_graph_label"] == "実行"
    started = client.post(f"{base}/loop:start", json={}, headers=HEADERS)
    assert started.json()["graph"] == "write"
    run = wait_until(
        lambda: (
            (runs := client.get(f"{base}/runs").json()["items"])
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
    assert "第 1 章" in client.get(f"/api/v1/books/{book_id}/site/chapters/ch01.html").text
    assert client.get(f"/api/v1/books/{book_id}/site/").status_code == 200
    assert client.get(f"/api/v1/books/{book_id}/site/..%2Fbook.json").status_code == 404
    assert client.get(f"/api/v1/books/{book_id}/site/nothing.html").status_code == 404


def test_same_english_name_is_refused_but_same_title_is_not(client):
    first = {"name": "本", "slug": "first"}
    same_title = {"name": "本", "slug": "second"}
    same_name = {"name": "別の本", "slug": "first", "simulate": True}
    assert client.post("/api/v1/books", json=first, headers=HEADERS).status_code == 201
    assert client.post("/api/v1/books", json=same_title, headers=HEADERS).status_code == 201
    assert client.post("/api/v1/books", json=same_name, headers=HEADERS).status_code == 409
    blank = {"name": " ", "slug": "blank"}
    assert client.post("/api/v1/books", json=blank, headers=HEADERS).status_code == 422


def test_operations_need_the_page_token_and_origin(client, library):
    created = client.post("/api/v1/books", json={"name": "本", "slug": "hon"}, headers=HEADERS)
    book_id = created.json()["book"]["id"]
    missing = client.post(f"/api/v1/books/{book_id}/loop:start", json={})
    assert missing.status_code == 403
    assert missing.headers["X-Textbook-Token-Problem"] == "missing"
    assert "付いていません" in missing.json()["detail"]
    # サーバーを起動し直すと変わるトークン（古いトークン）は、違うと言って断る
    stale = {"X-Textbook-Token": "old-token", "Origin": "http://127.0.0.1:8765"}
    mismatched = client.post(f"/api/v1/books/{book_id}/loop:start", json={}, headers=stale)
    assert mismatched.status_code == 403
    assert mismatched.headers["X-Textbook-Token-Problem"] == "mismatch"
    assert "今のサーバーのトークンと違います" in mismatched.json()["detail"]
    assert client.get("/api/v1/token").json()["token"] == TOKEN
    evil = {"X-Textbook-Token": TOKEN, "Origin": "https://evil.example"}
    evil_start = client.post(f"/api/v1/books/{book_id}/loop:start", json={}, headers=evil)
    assert evil_start.status_code == 403
    assert client.post("/api/v1/books", json={"name": "x"}).status_code == 403
    assert client.post(f"/api/v1/books/{book_id}/loop:stop", headers=HEADERS).status_code == 200
    assert (library.books_dir / book_id / "runs" / "STOP").exists()


def test_other_host_names_are_refused(client):
    response = client.get("/api/v1/books", headers={"Host": "evil.example:8765"})
    assert response.status_code == 421


def test_unknown_or_escaping_book_ids_are_404(client):
    assert client.get("/api/v1/books/nothing").status_code == 404
    assert client.get("/api/v1/books/..%2F..%2Fetc").status_code == 404


def test_index_carries_the_token(client):
    html = client.get("/").text
    assert TOKEN in html or "ビルドされていません" in html


# 画面（web/src/api）が使う API。ルーターを分けたり足したりしても、ここから落ちていないこと
SCREEN_OPERATIONS = {
    ("GET", "/api/v1/health"),
    ("GET", "/api/v1/server"),
    ("GET", "/api/v1/token"),
    ("GET", "/api/v1/books"),
    ("POST", "/api/v1/books"),
    ("GET", "/api/v1/books/{book_id}"),
    ("DELETE", "/api/v1/books/{book_id}"),
    ("POST", "/api/v1/books/{book_id}/loop:start"),
    ("PATCH", "/api/v1/books/{book_id}"),
    ("GET", "/api/v1/books/{book_id}/settings"),
    ("PATCH", "/api/v1/books/{book_id}/settings"),
    ("GET", "/api/v1/books/{book_id}/loop"),
    ("POST", "/api/v1/books/{book_id}:publish"),
    ("GET", "/api/v1/publish-settings"),
    ("PUT", "/api/v1/publish-settings"),
    ("GET", "/api/v1/books/{book_id}/versions"),
    ("GET", "/api/v1/books/{book_id}/backup"),
    ("PUT", "/api/v1/books/{book_id}/backup"),
    ("POST", "/api/v1/books/{book_id}/backup:create-repository"),
    ("POST", "/api/v1/books/{book_id}/backup:push"),
    ("GET", "/api/v1/agent-login"),
    ("PUT", "/api/v1/agent-login"),
    ("DELETE", "/api/v1/agent-login"),
    ("POST", "/api/v1/agent-login:verify"),
    ("POST", "/api/v1/books/{book_id}/loop:restart"),
    ("POST", "/api/v1/books/{book_id}/loop:stop"),
    ("GET", "/api/v1/books/{book_id}/documents"),
    ("GET", "/api/v1/books/{book_id}/intake"),
    ("POST", "/api/v1/books/{book_id}/intake/turns"),
    ("PUT", "/api/v1/books/{book_id}/intake/draft"),
    ("PUT", "/api/v1/books/{book_id}/intake/resources/{name}"),
    ("DELETE", "/api/v1/books/{book_id}/intake/resources/{name}"),
    ("POST", "/api/v1/books/{book_id}/intake:commit"),
    ("POST", "/api/v1/books/{book_id}/intake/change:decide"),
    ("POST", "/api/v1/books/{book_id}/intake/change:assess"),
    ("GET", "/api/v1/books/{book_id}/requirements"),
    ("GET", "/api/v1/books/{book_id}/requirements/{number}"),
    ("GET", "/api/v1/requirements"),
    ("GET", "/api/v1/jobs"),
    ("GET", "/api/v1/jobs/{job_id}"),
    ("POST", "/api/v1/jobs/{job_id}:cancel"),
    ("GET", "/api/v1/books/{book_id}/finish"),
    ("GET", "/api/v1/books/{book_id}/revisions"),
    ("POST", "/api/v1/books/{book_id}/revisions"),
    ("GET", "/api/v1/books/{book_id}/revisions/{item_id}"),
    ("PATCH", "/api/v1/books/{book_id}/revisions/{item_id}"),
    ("POST", "/api/v1/books/{book_id}/revisions:import-checks"),
    ("GET", "/api/v1/books/{book_id}/chat"),
    ("POST", "/api/v1/books/{book_id}/chat/messages"),
    ("POST", "/api/v1/books/{book_id}/chat/proposals/{proposal_id}:accept"),
    ("POST", "/api/v1/books/{book_id}:change-id"),
    ("GET", "/api/v1/books/{book_id}/ledger/entries"),
    ("GET", "/api/v1/books/{book_id}/links"),
    ("GET", "/api/v1/links"),
    ("GET", "/api/v1/books/{book_id}/ledger/entries/{entry_id}"),
    ("PATCH", "/api/v1/books/{book_id}/ledger/entries/{entry_id}"),
    ("POST", "/api/v1/books/{book_id}/ledger/entries/{entry_id}:approve"),
    ("POST", "/api/v1/books/{book_id}/ledger/entries/{entry_id}:reject"),
    ("POST", "/api/v1/books/{book_id}/ledger/entries/{entry_id}:replace-value"),
    ("POST", "/api/v1/books/{book_id}/ledger:approve-all"),
    ("POST", "/api/v1/books/{book_id}/ledger:triage"),
    ("GET", "/api/v1/books/{book_id}/runs"),
    ("GET", "/api/v1/books/{book_id}/runs/{run_id}"),
    ("GET", "/api/v1/books/{book_id}/runs/{run_id}/spans"),
    ("GET", "/api/v1/books/{book_id}/runs/{run_id}/metrics"),
    ("GET", "/api/v1/books/{book_id}/runs/{run_id}/sessions/{log_name}"),
    ("GET", "/api/v1/books/{book_id}/runs/{run_id}/stream"),
}


def operations(client) -> set[tuple[str, str]]:
    paths = client.app.openapi()["paths"]
    return {(method.upper(), path) for path, item in paths.items() for method in item}


def test_every_screen_operation_is_served(client):
    assert operations(client) == SCREEN_OPERATIONS


def test_every_state_changing_operation_needs_the_token(client):
    """GET 以外の操作は、どのルーターのものでも、トークンがなければ断る（本を引く前に）。"""
    changing = sorted(op for op in operations(client) if op[0] != "GET")
    assert len(changing) == 35
    for method, path in changing:
        concrete = path.replace("{book_id}", "ない本")
        concrete = concrete.replace("{job_id}", "job-0000000000000000-00000000")
        for name in ("item_id", "entry_id", "proposal_id"):
            concrete = concrete.replace("{" + name + "}", "x")
        response = client.request(method, concrete, json={})
        assert response.status_code == 403, (method, path, response.status_code)


def test_startup_clears_thinking_markers_left_by_a_crashed_server(client, library):
    from fastapi.testclient import TestClient

    from textbook_creator.entrypoints.bootstrap import open_book

    book = library.create("本")
    services = open_book(book.root)
    for marker in (services.intake.busy_path, services.chat.busy_path):
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("1")
    with TestClient(client.app):  # 起動（lifespan）
        assert not services.intake.busy_path.exists()
        assert not services.chat.busy_path.exists()


def test_a_file_in_the_books_folder_does_not_break_the_list_or_startup(client, library):
    from fastapi.testclient import TestClient

    client.post("/api/v1/books", json={"name": "本", "slug": "hon"}, headers=HEADERS)
    (library.books_dir / ".DS_Store").write_bytes(b"\x00")
    with TestClient(client.app) as started:  # 起動（lifespan で本を一覧する）
        response = started.get("/api/v1/books")
    assert response.status_code == 200
    assert [summary["book"]["id"] for summary in response.json()["items"]] == ["hon"]
