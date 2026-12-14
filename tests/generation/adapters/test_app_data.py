"""アプリのデータの置き場所と、古い置き場所からの移り（ADR 0075・#445）。"""

import sys

from evertome.generation.adapters import app_data


def test_mac_folder_is_named_evertome(tmp_path, monkeypatch):
    monkeypatch.delenv("EVERTOME_APP_DATA_DIR", raising=False)
    monkeypatch.delenv("TEXTBOOK_APP_DATA_DIR", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(app_data.Path, "home", lambda: tmp_path)
    assert app_data.default_data_dir() == tmp_path / "Library" / "Application Support" / "Evertome"


def test_other_systems_use_local_share_evertome(tmp_path, monkeypatch):
    monkeypatch.delenv("EVERTOME_APP_DATA_DIR", raising=False)
    monkeypatch.delenv("TEXTBOOK_APP_DATA_DIR", raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(app_data.Path, "home", lambda: tmp_path)
    assert app_data.default_data_dir() == tmp_path / ".local" / "share" / "evertome"


def test_legacy_folder_is_moved_when_the_new_one_is_missing(tmp_path, monkeypatch):
    monkeypatch.delenv("EVERTOME_APP_DATA_DIR", raising=False)
    monkeypatch.delenv("TEXTBOOK_APP_DATA_DIR", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(app_data.Path, "home", lambda: tmp_path)
    legacy = tmp_path / "Library" / "Application Support" / "Textbook Creator"
    legacy.mkdir(parents=True)
    (legacy / "login.json").write_text("{}", encoding="utf-8")
    moved = app_data.default_data_dir()
    assert (moved / "login.json").read_text(encoding="utf-8") == "{}"
    assert not legacy.exists()


def test_nothing_moves_when_both_folders_exist(tmp_path, monkeypatch):
    monkeypatch.delenv("EVERTOME_APP_DATA_DIR", raising=False)
    monkeypatch.delenv("TEXTBOOK_APP_DATA_DIR", raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(app_data.Path, "home", lambda: tmp_path)
    legacy = tmp_path / ".local" / "share" / "textbook-creator"
    new = tmp_path / ".local" / "share" / "evertome"
    legacy.mkdir(parents=True)
    new.mkdir(parents=True)
    assert app_data.default_data_dir() == new
    assert legacy.exists()


def test_configured_folder_is_used_as_is(tmp_path, monkeypatch):
    monkeypatch.setenv("EVERTOME_APP_DATA_DIR", str(tmp_path / "here"))
    assert app_data.default_data_dir() == tmp_path / "here"
