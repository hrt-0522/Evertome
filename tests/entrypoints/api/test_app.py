import time

from joserfc import jwt
from joserfc.jwk import RSAKey

from evertome.entrypoints.api.security import RequestGuard

from .conftest import AUDIENCE, AUTH, ISSUER, TOKEN, make_token

HEADERS = {**AUTH, "Origin": "http://127.0.0.1:8765"}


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


def test_operations_need_an_access_token_with_the_right_scope(client, library):
    created = client.post("/api/v1/books", json={"name": "本", "slug": "hon"}, headers=HEADERS)
    book_id = created.json()["book"]["id"]
    start = f"/api/v1/books/{book_id}/loop:start"
    anonymous = {"Authorization": "", "Origin": "http://127.0.0.1:8765"}
    missing = client.post(start, json={}, headers=anonymous)
    assert missing.status_code == 401
    assert missing.json()["code"] == "unauthenticated"
    # MCP などのクライアントが提供元を探せるよう、資源のメタデータの場所を返す（RFC 9728）
    challenge = missing.headers["WWW-Authenticate"]
    assert challenge.startswith("Bearer resource_metadata=")
    metadata = client.get("/.well-known/oauth-protected-resource", headers=anonymous).json()
    assert metadata["authorization_servers"] == [ISSUER]
    assert metadata["resource"].endswith("/api/v1")
    assert client.get("/api/v1/books", headers=anonymous).status_code == 401
    assert client.get("/api/v1/health", headers=anonymous).status_code == 200
    assert client.get("/api/v1/token").status_code == 404

    # 確かめられないトークンは 401（期限切れ・宛先違い・発行元違い・知らない鍵・形が違う）
    other_key = RSAKey.generate_key(2048, parameters={"kid": "other"}, private=True)
    forged = jwt.encode(
        {"alg": "RS256", "kid": "other"},
        {"iss": ISSUER, "aud": AUDIENCE, "sub": "x", "exp": int(time.time()) + 60},
        other_key,
    )
    for bad in (
        make_token(exp=int(time.time()) - 3600),
        make_token(aud="https://other.test/api"),
        make_token(iss="https://evil.test/"),
        forged,
        "not-a-jwt",
    ):
        refused = client.get("/api/v1/books", headers={"Authorization": f"Bearer {bad}"})
        assert refused.status_code == 401, bad

    # 読むだけのトークンでは、状態を変える操作も admin の操作もできない
    reader = {"Authorization": f"Bearer {make_token(scopes=('read',))}"}
    assert client.get("/api/v1/books", headers=reader).status_code == 200
    refused = client.post(start, json={}, headers=reader)
    assert (refused.status_code, refused.json()["code"]) == (403, "insufficient_scope")
    assert client.delete(f"/api/v1/books/{book_id}", headers=reader).status_code == 403
    # Auth0 の RBAC の permissions でも範囲が届く
    operator = {"Authorization": f"Bearer {make_token(scopes=(), permissions=['read', 'operate'])}"}
    assert client.get("/api/v1/session", headers=operator).json()["scopes"] == ["read", "operate"]
    assert client.delete(f"/api/v1/books/{book_id}", headers=operator).status_code == 403

    assert client.post(f"/api/v1/books/{book_id}/loop:stop", headers=HEADERS).status_code == 200
    assert (library.books_dir / book_id / "runs" / "STOP").exists()
    # 書き換える操作は、だれが（sub）どのクライアントでしたかと一緒に記録に残る
    audit = (library.books_dir / ".server" / "audit.jsonl").read_text(encoding="utf-8")
    assert '"subject": "auth0|tester"' in audit and "loop:stop" in audit


def test_the_mac_screen_logs_in_with_a_cookie_and_checks_the_origin(client, monkeypatch):
    anonymous = {"Authorization": ""}
    # 外（この Mac の上ではない）からは、提供元を通さずにクッキーを受け取れない
    local = client.post("/api/v1/session:local", headers=anonymous)
    assert (local.status_code, local.json()["code"]) == (403, "not_local")

    monkeypatch.setattr(RequestGuard, "is_local", lambda self, request: True)
    login = client.post("/api/v1/session:local", headers=anonymous)
    assert login.status_code == 200
    cookie = login.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie
    session = client.get("/api/v1/session", headers=anonymous).json()
    assert (session["kind"], session["scopes"]) == ("local", ["read", "operate", "admin"])
    # クッキーで来た、状態を変える操作は、送り元が自分の画面でなければ断る
    body = {"name": "本", "slug": "hon"}
    evil = {**anonymous, "Origin": "https://evil.example"}
    refused = client.post("/api/v1/books", json=body, headers=evil)
    assert (refused.status_code, refused.json()["code"]) == (403, "foreign_origin")
    assert client.post("/api/v1/books", json=body, headers=anonymous).status_code == 403
    mine = {**anonymous, "Origin": "http://127.0.0.1:8765"}
    assert client.post("/api/v1/books", json=body, headers=mine).status_code == 201
    assert client.delete("/api/v1/session", headers=mine).status_code == 204
    client.cookies.clear()
    assert client.get("/api/v1/books", headers=anonymous).status_code == 401


def test_only_direct_local_requests_count_as_the_mac_screen(client):
    guard = client.app.state.api.guard

    class Local:
        client = type("Address", (), {"host": "127.0.0.1"})()
        headers = {"host": "127.0.0.1:8765"}

    assert guard.is_local(Local())
    Local.headers = {"host": "127.0.0.1:8765", "x-forwarded-for": "100.64.0.2"}
    assert not guard.is_local(Local())  # Tailscale serve などの中継を通った
    Local.headers = {"host": "mac.tail.ts.net"}
    assert not guard.is_local(Local())
    Local.client = type("Address", (), {"host": "100.64.0.2"})()
    Local.headers = {"host": "127.0.0.1:8765"}
    assert not guard.is_local(Local())


def test_other_host_names_are_refused(client):
    response = client.get("/api/v1/books", headers={"Host": "evil.example:8765"})
    assert response.status_code == 421


def test_unknown_or_escaping_book_ids_are_404(client):
    assert client.get("/api/v1/books/nothing").status_code == 404
    assert client.get("/api/v1/books/..%2F..%2Fetc").status_code == 404


def test_index_carries_no_secret(client):
    html = client.get("/").text
    assert TOKEN not in html and "__TEXTBOOK_TOKEN__" not in html


# 画面（clients/web/src/api）が使う API。ルーターを分けたり足したりしても、ここから落ちていないこと
SCREEN_OPERATIONS = {
    ("GET", "/api/v1/health"),
    ("GET", "/api/v1/server"),
    ("GET", "/api/v1/session"),
    ("POST", "/api/v1/session:local"),
    ("DELETE", "/api/v1/session"),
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
    ("POST", "/api/v1/books/{book_id}:rollback"),
    ("GET", "/api/v1/books/{book_id}/deployments"),
    ("GET", "/api/v1/publish-settings"),
    ("PUT", "/api/v1/publish-settings"),
    ("GET", "/api/v1/books/{book_id}/versions"),
    # 約束 4（画面ではなく評価の基盤が読む。#341・#321）と、公開に出ている本の採点（#343）
    ("GET", "/api/v1/books/{book_id}/versions/{book_version}/progress"),
    ("GET", "/api/v1/books/{book_id}/versions/{book_version}/changes"),
    ("GET", "/api/v1/books/{book_id}/versions/{book_version}/chapters/{chapter_id}/diff"),
    ("GET", "/api/v1/books/{book_id}/publish-conditions"),
    ("POST", "/api/v1/books/{book_id}:evaluate"),
    ("GET", "/api/v1/problem-sets"),
    ("GET", "/api/v1/experiment-models"),
    ("POST", "/api/v1/experiments"),
    ("POST", "/api/v1/experiments/{problem_set}:evaluate"),
    ("POST", "/api/v1/experiments/{problem_set}:evaluate-with-llm"),
    ("GET", "/api/v1/experiments/{problem_set}/comparison"),
    ("POST", "/api/v1/books/{book_id}:evaluate-with-llm"),
    ("GET", "/api/v1/books/{book_id}/evaluations"),
    ("GET", "/api/v1/books/{book_id}/evaluations/trend"),
    # 本をまたいだ費用（#534）
    ("GET", "/api/v1/usage/daily"),
    ("GET", "/api/v1/books/{book_id}/versions/{book_version}/chapters"),
    ("GET", "/api/v1/books/{book_id}/versions/{book_version}/chapters/{chapter_id}"),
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
    ("GET", "/api/v1/books/{book_id}/chapters"),
    ("GET", "/api/v1/books/{book_id}/chapters/{chapter_id}"),
    ("GET", "/api/v1/status"),
    ("GET", "/api/v1/traces"),
    ("GET", "/api/v1/books/{book_id}/traces"),
    ("GET", "/api/v1/books/{book_id}/traces/{trace_id}"),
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
    ("GET", "/api/v1/events"),
}


def operations(client) -> set[tuple[str, str]]:
    paths = client.app.openapi()["paths"]
    return {(method.upper(), path) for path, item in paths.items() for method in item}


def test_every_screen_operation_is_served(client):
    assert operations(client) == SCREEN_OPERATIONS


def test_every_operation_needs_a_key(client):
    """鍵なしで呼べる操作（生きているか・画面のログイン）のほかは、どのルーターのものでも、
    鍵がなければ断る（本を引く前に）。"""
    public = {("GET", "/api/v1/health"), ("POST", "/api/v1/session:local")}
    guarded = sorted(operations(client) - public)
    assert len(guarded) == len(SCREEN_OPERATIONS) - len(public)
    for method, path in guarded:
        concrete = path.replace("{book_id}", "ない本")
        concrete = concrete.replace("{job_id}", "job-0000000000000000-00000000")
        for name in (
            "item_id",
            "chapter_id",
            "trace_id",
            "entry_id",
            "proposal_id",
            "run_id",
            "log_name",
            "number",
            "name",
            "problem_set",
        ):
            concrete = concrete.replace("{" + name + "}", "x")
        if path.endswith("/events"):
            continue  # SSE でなく JSON で答えるが、ほかと同じ依存関係を通る（下で確かめる）
        response = client.request(method, concrete, json={}, headers={"Authorization": ""})
        assert response.status_code == 401, (method, path, response.status_code)
    assert client.get("/api/v1/events", headers={"Authorization": ""}).status_code == 401


def test_startup_clears_thinking_markers_left_by_a_crashed_server(client, library):
    from fastapi.testclient import TestClient

    from evertome.entrypoints.bootstrap import open_book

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
    with TestClient(client.app, headers=AUTH) as started:  # 起動（lifespan で本を一覧する）
        response = started.get("/api/v1/books")
    assert response.status_code == 200
    assert [summary["book"]["id"] for summary in response.json()["items"]] == ["hon"]
