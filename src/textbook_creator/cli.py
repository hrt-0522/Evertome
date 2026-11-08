"""textbook コマンド。

textbook serve [--port 8765]     画面のサーバーを動かす（http://127.0.0.1:8765）
textbook launchd [--write]       画面のサーバーを launchd で常駐させる設定を出す・書く
textbook books                   本の一覧
textbook loop --book DIR <run|daemon|status|check> [--simulate]
                                 1 冊のループを動かす（ふだんは画面のサーバーが呼ぶ）
"""

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path

from textbook_creator.book.app import make_app
from textbook_creator.book.library import Library
from textbook_creator.engine.app import make_runner, print_report, run_daemon
from textbook_creator.engine.daemon import current_path_env, render_launchd_plist
from textbook_creator.engine.runtime.reader import RunReader

SERVER_LABEL = "local.textbook-creator.server"
REPOSITORY = Path(__file__).resolve().parents[2]  # textbook_creator のフォルダ


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="textbook", description="Textbook Creator")
    commands = parser.add_subparsers(dest="command", required=True)
    serve_parser = commands.add_parser("serve", help="画面のサーバーを動かす")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8765)
    launchd_parser = commands.add_parser("launchd", help="画面のサーバーを常駐させる設定")
    launchd_parser.add_argument("--write", action="store_true")
    commands.add_parser("books", help="本の一覧")
    loop_parser = commands.add_parser("loop", help="1 冊のループを動かす")
    loop_parser.add_argument("--book", type=Path, required=True)
    loop_parser.add_argument("action", choices=["run", "daemon", "status", "check"])
    loop_parser.add_argument(
        "--simulate", action="store_true", help="作り物のセッションで動かす（利用枠を使わない）"
    )
    loop_parser.add_argument("--simulate-step", type=float, default=0.4)
    arguments = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(message)s")
    if arguments.command == "serve":
        return serve(arguments.host, arguments.port)
    if arguments.command == "launchd":
        return write_server_launchd(arguments.write)
    if arguments.command == "books":
        for book in Library().books():
            mark = "（作り物）" if book.simulate else ""
            print(f"{book.id:<32} {book.name}{mark}")
        return 0
    return loop(arguments)


def loop(arguments: argparse.Namespace) -> int:
    app = make_app(arguments.book)
    if arguments.action == "status":
        for run in RunReader(app.settings.runs_dir).list_runs()[:20]:
            print(f"{run['run_id']:<40} {run['status']:<10} {run.get('outcome') or ''}")
        return 0
    runner = make_runner(app, arguments.simulate, arguments.simulate_step)
    if arguments.action == "check":
        runner.preflight(app.entry_graph)
        print("検査を通りました")
        return 0
    if arguments.action == "daemon":
        return run_daemon(app, runner)
    return print_report(asyncio.run(runner.start(app.entry_graph, app.initial_context())))


def serve(host: str, port: int) -> int:
    import uvicorn

    from textbook_creator.server.security import RequestGuard
    from textbook_creator.server.server import create_app

    library = Library()
    app = create_app(library, guard=RequestGuard(port))
    print(f"画面：http://{host}:{port}（本の置き場所：{library.books_dir}）")
    uvicorn.run(app, host=host, port=port, log_level="warning")
    return 0


def write_server_launchd(write: bool) -> int:
    log_directory = REPOSITORY / "logs"
    log_directory.mkdir(parents=True, exist_ok=True)
    plist = render_launchd_plist(
        SERVER_LABEL,
        [os.path.normpath(Path(sys.executable).absolute()), "-m", "textbook_creator", "serve"],
        REPOSITORY,
        log_directory,
        current_path_env(),
        keep_alive_always=True,
    )
    if not write:
        print(plist)
        return 0
    target = Path.home() / "Library" / "LaunchAgents" / f"{SERVER_LABEL}.plist"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(plist, encoding="utf-8")
    print(f"書きました：{target}")
    print(f"有効にする：launchctl bootstrap gui/$(id -u) {target}")
    print(f"再起動：    launchctl kickstart -k gui/$(id -u)/{SERVER_LABEL}")
    print(f"止める：    launchctl bootout gui/$(id -u)/{SERVER_LABEL}")
    return 0
