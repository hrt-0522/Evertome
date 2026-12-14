import plistlib

from evertome.entrypoints.launchd import render_launchd_plist
from evertome.generation.application.loops import decide_daemon_action


def run(run_id: str, status: str, graph: str = "book") -> dict:
    return {"run_id": run_id, "status": status, "graph": graph}


def test_no_runs_starts_a_new_one():
    assert decide_daemon_action([], "book").kind == "start"


def test_unfinished_latest_run_is_resumed_even_after_a_crash():
    for status in ("running", "waiting", "paused", "stopped"):
        action = decide_daemon_action([run("r2", status), run("r1", "completed")], "book")
        assert (action.kind, action.run_id) == ("resume", "r2")


def test_finished_or_failed_runs_are_left_alone():
    assert decide_daemon_action([run("r2", "completed")], "book").kind == "done"
    assert decide_daemon_action([run("r2", "failed")], "book").kind == "failed"


def test_runs_of_other_graphs_are_ignored():
    action = decide_daemon_action([run("x", "running", "other"), run("r1", "stopped")], "book")
    assert action.run_id == "r1"


def test_server_plist_is_always_kept_alive(tmp_path):
    arguments = ["/venv/bin/python", "-m", "evertome", "serve"]
    text = render_launchd_plist(
        "local.textbook-creator.server",
        arguments,
        tmp_path,
        tmp_path / "logs",
        "server",
        "/usr/bin:/bin",
        keep_alive_always=True,
        process_type="Interactive",
    )
    plist = plistlib.loads(text.encode())
    assert plist["ProcessType"] == "Interactive"
    assert plist["Label"] == "local.textbook-creator.server"
    assert plist["ProgramArguments"] == arguments
    assert plist["KeepAlive"] is True
    assert plist["RunAtLoad"] is True
    assert plist["StandardErrorPath"].endswith("logs/server.err")


def test_plist_without_always_restarts_only_after_a_crash(tmp_path):
    text = render_launchd_plist("x", ["/bin/true"], tmp_path, tmp_path, "x", "/usr/bin")
    plist = plistlib.loads(text.encode())
    assert plist["KeepAlive"] == {"SuccessfulExit": False}
    assert plist["ProcessType"] == "Standard"


def test_log_file_names_come_from_the_caller(tmp_path):
    text = render_launchd_plist("x", ["/bin/true"], tmp_path, tmp_path / "logs", "loop", "/usr/bin")
    plist = plistlib.loads(text.encode())
    assert plist["StandardOutPath"].endswith("logs/loop.out")
    assert plist["StandardErrorPath"].endswith("logs/loop.err")


def test_server_launchd_runs_in_the_repository_folder(capsys):
    # 作業フォルダとログは evertome のフォルダ（src の下ではない）（#300）
    from pathlib import Path

    from evertome.entrypoints import cli

    repository = Path(__file__).resolve().parents[3]
    assert cli.REPOSITORY == repository
    assert cli.write_server_launchd(write=False) == 0
    plist = plistlib.loads(capsys.readouterr().out.encode())
    assert plist["WorkingDirectory"] == str(repository)
    assert plist["StandardErrorPath"] == str(repository / "logs" / "server.err")


def test_the_worker_is_kept_alive_next_to_the_server():
    # 仕事はワーカーが別のプロセスで動かす（#270）。道具を更新すると手の空いたときに
    # 自分で止まるので、いつでも起こし直す
    from evertome.entrypoints import cli

    plists = {label: plistlib.loads(text.encode()) for label, text in cli.launchd_plists().items()}
    assert set(plists) == {cli.SERVER_LABEL, cli.WORKER_LABEL}
    worker = plists[cli.WORKER_LABEL]
    assert worker["ProgramArguments"][-2:] == ["evertome", "worker"]
    assert worker["KeepAlive"] is True
    assert worker["StandardErrorPath"].endswith("logs/worker.err")
    assert plists[cli.SERVER_LABEL]["ProgramArguments"][-1] == "serve"
