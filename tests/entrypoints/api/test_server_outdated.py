"""道具を更新したあと、画面のサーバーが古いコードのまま動いていることに気づけるか。

サーバーは起動した時刻を覚えておき、パッケージのコードがそれより新しければ
「古いコードで動いている」とする（ループと同じ newest_code_time で比べる）。
"""

import time

from fastapi.testclient import TestClient

from textbook_creator.adapters.fake.backup import LocalBackupRepositories
from textbook_creator.entrypoints.api.app import create_app
from textbook_creator.entrypoints.api.deps import RESTART_SERVER
from textbook_creator.entrypoints.api.security import RequestGuard
from textbook_creator.entrypoints.api.version import API_VERSION
from textbook_creator.entrypoints.bootstrap import (
    make_access,
    make_login,
    make_publisher,
    make_supervisor,
    open_book,
)

from .conftest import AUTH, seed_test_key


def make_client(library, static_dir=None) -> TestClient:
    options = {} if static_dir is None else {"static_dir": static_dir}
    seed_test_key(library.books_dir)
    app = create_app(
        library,
        make_supervisor(library),
        RequestGuard(8765, extra_hosts=("testserver",)),
        supervise=False,
        open_book=open_book,
        publisher=make_publisher(library.books_dir),
        agent_login=make_login(),
        backup_repositories=LocalBackupRepositories(library.books_dir.parent / "github"),
        **make_access(library.books_dir),
        **options,
    )
    return TestClient(app, headers=AUTH)


def test_server_says_the_code_is_current_right_after_start(client):
    assert client.get("/api/v1/health").json() == {"ok": True}
    body = client.get("/api/v1/server").json()
    assert body["api_version"] == API_VERSION
    assert body["code_outdated"] is False
    assert body["started_at"] <= time.time()


def test_server_says_outdated_when_the_code_is_newer_than_the_server(client):
    client.app.state.api.started_at = 0.0  # コードより前に起動したことにする
    body = client.get("/api/v1/server").json()
    assert body["code_outdated"] is True
    # 起こし直し方は動かしている場所（launchd など）で違うので、API では返さない
    assert "restart_command" not in body


def test_missing_screen_on_a_current_server_says_build_it(library, tmp_path):
    client = make_client(library, static_dir=tmp_path / "no-static")
    assert "画面がビルドされていません" in client.get("/").text


def test_missing_screen_on_an_outdated_server_says_restart_it(library, tmp_path):
    client = make_client(library, static_dir=tmp_path / "no-static")
    client.app.state.api.started_at = 0.0
    page = client.get("/").text
    assert "画面のサーバーが、道具を更新する前の古いコードで動いています" in page
    assert RESTART_SERVER in page
    assert "ビルドされていません" not in page
