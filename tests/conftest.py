import pytest
from support import FakeClock, book_registry

from textbook_creator.workflow.model import Registry


@pytest.fixture
def registry() -> Registry:
    return book_registry()


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture(autouse=True)
def isolated_git_config(monkeypatch, tmp_path_factory):
    """本のバージョンの記録（#86）は本物の git を使う。

    手元の git の設定（署名など）に左右されない。
    """
    config = tmp_path_factory.mktemp("git") / "gitconfig"
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


@pytest.fixture(autouse=True)
def isolated_app_data(monkeypatch, tmp_path_factory):
    """アプリ専用のログインの置き場所（adapters/claude/login.py）を、テストごとの一時フォルダにする。"""
    monkeypatch.setenv("TEXTBOOK_APP_DATA_DIR", str(tmp_path_factory.mktemp("app-data")))
