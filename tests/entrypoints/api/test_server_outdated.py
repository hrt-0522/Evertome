"""道具を更新したあと、画面のサーバーが古いコードのまま動いていることに気づけるか。

サーバーは起動した時刻を覚えておき、パッケージのコードがそれより新しければ
「古いコードで動いている」とする（ループと同じ newest_code_time で比べる）。
"""

import time

from fastapi.testclient import TestClient

from evertome.entrypoints.api.app import create_app
from evertome.entrypoints.api.deps import RESTART_SERVER
from evertome.entrypoints.api.security import RequestGuard
from evertome.entrypoints.api.version import API_VERSION
from evertome.entrypoints.bootstrap import (
    make_delivery,
    make_login,
    make_supervisor,
    open_book,
)
from evertome.generation.adapters.fake.backup import LocalBackupRepositories

from .conftest import AUTH, fake_access


def make_client(library, static_dir=None) -> TestClient:
    options = {} if static_dir is None else {"static_dir": static_dir}
    app = create_app(
        library,
        make_supervisor(library),
        RequestGuard(8765, extra_hosts=("testserver",)),
        supervise=False,
        open_book=open_book,
        delivery=make_delivery(library.books_dir),
        agent_login=make_login(),
        backup_repositories=LocalBackupRepositories(library.books_dir.parent / "github"),
        **fake_access(library.books_dir),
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
    assert "画面がまだ入っていません" in client.get("/").text


def test_missing_screen_on_an_outdated_server_says_restart_it(library, tmp_path):
    client = make_client(library, static_dir=tmp_path / "no-static")
    client.app.state.api.started_at = 0.0
    page = client.get("/").text
    assert "画面のサーバーが、道具を更新する前の古いコードで動いています" in page
    assert RESTART_SERVER in page
    assert "ビルドされていません" not in page


def test_server_says_whether_a_worker_is_running(library):
    """仕事はワーカーが動かす（#270）。動いているワーカーがなければ、画面が知らせる。"""
    app = create_app(
        library,
        make_supervisor(library),
        RequestGuard(8765, extra_hosts=("testserver",)),
        supervise=False,
        open_book=open_book,
        delivery=make_delivery(library.books_dir),
        agent_login=make_login(),
        backup_repositories=LocalBackupRepositories(library.books_dir.parent / "github"),
        **{**fake_access(library.books_dir), "inline_worker": False},
    )
    with TestClient(app, headers=AUTH) as alone:
        assert alone.get("/api/v1/server").json()["worker_running"] is False
    with make_client(library) as with_worker:  # サーバーの中でワーカーも動かす
        assert with_worker.get("/api/v1/server").json()["worker_running"] is True
