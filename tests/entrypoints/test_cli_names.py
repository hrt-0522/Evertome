"""道具の部品名とコマンドの名前（ADR 0075・#444）。"""

import importlib
import tomllib
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]


def test_package_is_named_evertome():
    package = importlib.import_module("evertome")
    assert Path(package.__file__).parent == REPOSITORY / "src" / "evertome"


def test_distribution_and_commands_are_named_evertome():
    project = tomllib.loads((REPOSITORY / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["name"] == "evertome"
    assert project["scripts"]["evertome"] == "evertome.entrypoints.cli:main"
    # 移るあいだは古いコマンドも残す
    assert project["scripts"]["textbook"] == "evertome.entrypoints.cli:legacy_main"


def test_cli_program_name_is_evertome(capsys):
    cli = importlib.import_module("evertome.entrypoints.cli")
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    assert capsys.readouterr().out.startswith("usage: evertome")


def test_legacy_command_warns_and_runs(capsys, monkeypatch):
    cli = importlib.import_module("evertome.entrypoints.cli")
    called: list[list[str] | None] = []
    monkeypatch.setattr(cli, "main", lambda argv=None: called.append(argv) or 0)
    assert cli.legacy_main(["books"]) == 0
    assert called == [["books"]]
    assert "evertome" in capsys.readouterr().err


def test_api_and_screen_are_titled_evertome():
    """画面と API の名前は Evertome（ADR 0075・#447）。"""
    from evertome.entrypoints.api.app import create_app  # noqa: F401  （読み込めること）

    index = (REPOSITORY / "clients" / "web" / "index.html").read_text(encoding="utf-8")
    assert "<title>Evertome</title>" in index
    openapi = (REPOSITORY / "api" / "openapi.json").read_text(encoding="utf-8")
    assert '"title": "Evertome"' in openapi
