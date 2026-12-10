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

from textbook_creator.adapters.fake.backup import LocalBackupRepositories
from textbook_creator.adapters.storage.library import Library
from textbook_creator.entrypoints.api.app import create_app
from textbook_creator.entrypoints.api.security import RequestGuard
from textbook_creator.entrypoints.bootstrap import (
    make_login,
    make_publisher,
    make_supervisor,
    open_book,
)

TOKEN = "test-token"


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
def client(library, backup) -> TestClient:
    app = create_app(
        library,
        make_supervisor(library),
        RequestGuard(8765, TOKEN, extra_hosts=("testserver",)),
        poll_seconds=0.05,
        supervise=False,
        open_book=open_book,
        publisher=make_publisher(library.books_dir),
        agent_login=make_login(),
        backup_repositories=backup,
    )
    return TestClient(app)


@pytest.fixture
def headers() -> dict[str, str]:
    """状態を変える操作に付ける、送り元とトークン。"""
    return {"X-Textbook-Token": TOKEN, "Origin": "http://127.0.0.1:8765"}


def patch_settings(client: TestClient, book_id: str, headers: dict[str, str], **changes):
    """本の設定を、今の etag を付けて直す（PATCH /books/{b}/settings。#144）。"""
    url = f"/api/v1/books/{book_id}/settings"
    etag = client.get(url).headers["ETag"]
    return client.patch(url, json=changes, headers={**headers, "If-Match": etag})


# ---- ビルドした画面を、本物のサーバーと Chromium で動かす ----------------------------


def chromium_ready() -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    with sync_playwright() as playwright:
        return Path(playwright.chromium.executable_path).exists()


needs_chromium = pytest.mark.skipif(not chromium_ready(), reason="Chromium がまだ入っていない")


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
        publisher=make_publisher(library.books_dir),
        agent_login=make_login(),
        backup_repositories=backup,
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
        opened = browser.new_page()
        errors: list[str] = []
        opened.on("pageerror", lambda error: errors.append(str(error)))
        yield opened
        browser.close()
        assert not errors, errors
