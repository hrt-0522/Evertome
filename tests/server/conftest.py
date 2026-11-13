"""画面のサーバーのテストで共通に使う、本の置き場と、サーバーにつないだクライアント。"""

import pytest
from fastapi.testclient import TestClient

from textbook_creator.adapters.storage.library import Library
from textbook_creator.server.security import RequestGuard
from textbook_creator.server.server import create_app
from textbook_creator.server.supervisor import Supervisor

TOKEN = "test-token"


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


@pytest.fixture
def headers() -> dict[str, str]:
    """状態を変える操作に付ける、送り元とトークン。"""
    return {"X-Textbook-Token": TOKEN, "Origin": "http://127.0.0.1:8765"}
