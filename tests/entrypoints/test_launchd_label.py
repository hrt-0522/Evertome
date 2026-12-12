"""常駐の名前（ADR 0075・#445）：local.evertome.server にし、古い登録を外す。"""

from evertome.entrypoints import cli


def test_server_label_is_evertome():
    assert cli.SERVER_LABEL == "local.evertome.server"
    assert cli.WORKER_LABEL == "local.evertome.worker"


def test_writing_launchd_removes_the_legacy_plist(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli.Path, "home", lambda: tmp_path)
    agents = tmp_path / "Library" / "LaunchAgents"
    agents.mkdir(parents=True)
    legacy = agents / "local.textbook-creator.server.plist"
    legacy.write_text("<plist/>", encoding="utf-8")
    assert cli.write_server_launchd(True) == 0
    assert (agents / "local.evertome.server.plist").exists()
    assert (agents / "local.evertome.worker.plist").exists()
    assert not legacy.exists()
    out = capsys.readouterr().out
    assert "launchctl bootout gui/$(id -u)/local.textbook-creator.server" in out


def test_tool_version_is_read_from_the_evertome_distribution():
    from importlib.metadata import version

    from evertome.entrypoints.telemetry import tool_version

    assert tool_version() == version("evertome")
