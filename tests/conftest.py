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


@pytest.fixture(autouse=True)
def short_simulated_steps(monkeypatch):
    """テストが起こすループのプロセス（textbook loop --simulate）の 1 歩を短くする（#406）。

    作り物のセッションは画面で本物らしく見せるために 1 歩 0.4 秒待つ。テストではその待ちが
    pytest の時間の 6 割を占めていた。確かめる中身は変えず、待ち時間だけを縮める。
    """
    monkeypatch.setenv("TEXTBOOK_SIMULATE_STEP_SECONDS", "0")
