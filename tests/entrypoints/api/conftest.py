"""画面のサーバーのテストで共通に使う、本の置き場と、サーバーにつないだクライアント。

server と page は、ビルドした画面を本物のサーバーと Chromium で動かすテストに使う
（needs_chromium を付ける）。
"""

import socket
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import KeySet, RSAKey
from tools import needs_tools

from evertome.entrypoints.api.app import create_app
from evertome.entrypoints.api.security import RequestGuard
from evertome.entrypoints.bootstrap import (
    make_delivery,
    make_job_queue,
    make_login,
    make_supervisor,
    open_book,
)
from evertome.generation.adapters.auth.oidc import OidcTokenVerifier
from evertome.generation.adapters.fake.backup import LocalBackupRepositories
from evertome.generation.adapters.storage.audit import AuditFile
from evertome.generation.adapters.storage.library import Library
from evertome.generation.domain.auth import SCOPES

# テストの ID 提供元（ADR 0044）。テスト用の署名の鍵で JWT を作り、JWKS もここから渡す（外に出ない）
SIGNING_KEY = RSAKey.generate_key(2048, parameters={"kid": "test-key"}, private=True)
ISSUER = "https://idp.test/"
AUDIENCE = "https://textbook.test/api/v1"


def make_token(scopes: tuple[str, ...] = SCOPES, **claims) -> str:
    """テストの提供元が出したアクセストークン（範囲は既定で全部）。"""
    now = int(time.time())
    payload = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "auth0|tester",
        "azp": "test-cli",
        "iat": now,
        "exp": now + 3600,
        "scope": " ".join(scopes),
        **claims,
    }
    return jwt.encode({"alg": "RS256", "kid": "test-key"}, payload, SIGNING_KEY)


def fake_verifier() -> OidcTokenVerifier:
    public = KeySet([SIGNING_KEY]).as_dict(private=False)
    return OidcTokenVerifier(ISSUER, AUDIENCE, "https://idp.test/jwks", fetch=lambda url: public)


def fake_access(books_dir: Path) -> dict:
    """create_app に渡す、テストの提供元と監査の記録と、仕事の列（ワーカーはサーバーの中）。"""
    return {
        "verifier": fake_verifier(),
        "audit": AuditFile(books_dir),
        "job_queue": make_job_queue(books_dir),
        "inline_worker": True,
    }


TOKEN = make_token()
AUTH = {"Authorization": f"Bearer {TOKEN}"}
# 鍵を付けない要求（client の既定のトークンを打ち消す）
NO_KEY = {"Authorization": ""}


@pytest.fixture
def library(tmp_path) -> Library:
    return Library(tmp_path / "books")


@pytest.fixture
def backup_root(tmp_path) -> Path:
    """控えのリポジトリを作る先（GitHub の代わり）。"""
    return tmp_path / "github"


@pytest.fixture
def backup(backup_root) -> LocalBackupRepositories:
    return LocalBackupRepositories(backup_root)


@pytest.fixture
def app(library, backup) -> FastAPI:
    """テストのサーバー（まだ起動していない）。"""
    return create_app(
        library,
        make_supervisor(library),
        RequestGuard(8765, extra_hosts=("testserver",)),
        poll_seconds=0.05,
        supervise=False,
        open_book=open_book,
        delivery=make_delivery(library.books_dir),
        agent_login=make_login(),
        backup_repositories=backup,
        **fake_access(library.books_dir),
    )


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    # 起動したまま渡す（仕事を動かすワーカーは、起動のときにサーバーの中で動き始める。#270）
    with TestClient(app, headers=AUTH) as started:
        yield started


@pytest.fixture
def headers() -> dict[str, str]:
    """状態を変える操作に付ける、鍵と送り元。"""
    return {**AUTH, "Origin": "http://127.0.0.1:8765"}


def wait_for_job(client: TestClient, location: str) -> dict:
    """仕事（202 で受け付けた長い処理。#149・#269）が終わるまで待ち、終わった仕事を返す。"""
    for _ in range(400):
        job = client.get(location).json()
        if job["state"] not in ("queued", "running"):
            return job
        time.sleep(0.05)
    raise AssertionError("仕事が終わりませんでした")


def run_job(client: TestClient, response, *, succeeded: bool = True) -> dict:
    """202 と Location を確かめ、仕事が終わるまで待つ。succeeded なら成功したことも確かめる。"""
    assert response.status_code == 202, response.text
    location = response.headers["Location"]
    assert location == f"/api/v1/jobs/{response.json()['id']}"
    job = wait_for_job(client, location)
    if succeeded:
        assert job["state"] == "succeeded", job
    return job


def patch_settings(client: TestClient, book_id: str, headers: dict[str, str], **changes):
    """本の設定を、今の etag を付けて直す（PATCH /books/{b}/settings。#144）。"""
    url = f"/api/v1/books/{book_id}/settings"
    etag = client.get(url).headers["ETag"]
    return client.patch(url, json=changes, headers={**headers, "If-Match": etag})


# ---- ビルドした画面を、本物のサーバーと Chromium で動かす ----------------------------


# 画面のテストは、ビルドした画面（git に入れない。#495）も要る
needs_chromium = needs_tools("chromium", "web")


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@dataclass
class ScreenServer:
    url: str
    app: FastAPI


@pytest.fixture
def server(library, backup) -> Iterator[ScreenServer]:
    """画面のサーバーを、空いているポートで裏に起こす。見回りはしない。"""
    port = free_port()
    app = create_app(
        library,
        make_supervisor(library),
        RequestGuard(port),
        supervise=False,
        open_book=open_book,
        delivery=make_delivery(library.books_dir),
        agent_login=make_login(),
        backup_repositories=backup,
        **fake_access(library.books_dir),
    )
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    running = uvicorn.Server(config)
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not running.started:
        assert time.monotonic() < deadline, "サーバーが起きませんでした"
        time.sleep(0.05)
    yield ScreenServer(f"http://127.0.0.1:{port}", app)
    running.should_exit = True
    thread.join(10)


@pytest.fixture
def page(server):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        # 画面の初めの言語はブラウザの言語で決まる（#429）。テストは日本語の画面で確かめる
        opened = browser.new_page(locale="ja-JP")
        errors: list[str] = []
        opened.on("pageerror", lambda error: errors.append(str(error)))
        yield opened
        browser.close()
        assert not errors, errors


@pytest.fixture
def reading_room(monkeypatch, tmp_path) -> tuple[Path, Path]:
    """Reading Room の手元の写し（作り物）を置き、reading-room deploy を作り物にする（#416）。

    公開を試すテストで使う。git の名前は、使う側のモジュールの git_identity で入れる。
    """
    from reading_room_fakes import make_reading_room, simulate_reading_room_deploy

    import evertome.delivery.adapters.reading_room as adapter

    clone, origin = make_reading_room(tmp_path)
    monkeypatch.setenv("EVERTOME_READING_ROOM_DIR", str(clone))
    monkeypatch.setattr(adapter, "run_command", simulate_reading_room_deploy)
    return clone, origin
