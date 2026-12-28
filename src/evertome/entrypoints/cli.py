"""evertome コマンド。

evertome serve [--port 8765] [--with-worker]
                                 画面のサーバーを動かす（http://127.0.0.1:8765）
evertome worker                  仕事（要件定義やチャットの返事・公開など）を動かすワーカー
evertome launchd [--write]       画面のサーバーとワーカーを launchd で常駐させる設定を出す・書く
evertome books                   本の一覧
evertome loop --book DIR <run|daemon|status|check> [--graph plan|write] [--simulate]
                                 1 冊のループを動かす（ふだんは画面のサーバーが呼ぶ）
evertome chapter --book DIR <章>  1 章のページと図を書き出し、機械の検査をする（執筆が使う）
evertome web install            ソースに合うビルドした画面を Release から受け取って入れる
evertome openapi [--check]       API の約束を api/openapi.json に書き出す（--check は差を見るだけ）
evertome contract-schemas [--check]
                                 基盤どうしの約束の JSON Schema を contracts/ に書き出す
"""

import argparse
import asyncio
import logging
import os
import signal
import sys
import time
from pathlib import Path

from evertome.common.environment import PREFIX, setting
from evertome.entrypoints.bootstrap import (
    book_app,
    lab_file,
    make_access,
    make_backup_repositories,
    make_delivery,
    make_evaluations,
    make_job_queue,
    make_login,
    make_runner,
    make_supervisor,
    open_book,
)
from evertome.entrypoints.launchd import ProcessType, current_path_env, render_launchd_plist
from evertome.entrypoints.observing import configure_span_files
from evertome.entrypoints.telemetry import configure_telemetry
from evertome.entrypoints.web_build import ensure_web_build
from evertome.generation.adapters.storage.library import Library
from evertome.generation.application.app import PHASE_LABELS
from evertome.generation.application.loops import print_report, run_daemon
from evertome.generation.application.versioning import (
    loop_started_message,
    loop_stopped_message,
    record_version,
)
from evertome.workflow.runtime.reader import RunReader

logger = logging.getLogger(__name__)

SERVER_LABEL = "local.evertome.server"
WORKER_LABEL = "local.evertome.worker"  # 仕事を動かすワーカー（#270）
# 名前を変える前の常駐の名前（ADR 0075・#445）。書き直すときに古い登録を外す
LEGACY_SERVER_LABEL = "local.textbook-creator.server"
REPOSITORY = Path(__file__).resolve().parents[3]  # evertome のフォルダ（src の 1 つ上）
# 作り物のセッションの 1 歩の待ち時間。画面で本物らしく動いて見えるように待つ。
# テストは環境変数で縮める（tests/conftest.py。待つだけで CI の時間を使っていた。#406）
DEFAULT_SIMULATE_STEP_SECONDS = 0.4
SIMULATE_STEP_SETTING = "SIMULATE_STEP_SECONDS"
SIMULATE_STEP_ENV = PREFIX + SIMULATE_STEP_SETTING  # EVERTOME_SIMULATE_STEP_SECONDS


def default_simulate_step() -> float:
    """--simulate-step の既定（環境変数 EVERTOME_SIMULATE_STEP_SECONDS があればその値）。"""
    value = setting(SIMULATE_STEP_SETTING)
    return float(value) if value else DEFAULT_SIMULATE_STEP_SECONDS


def legacy_main(argv: list[str] | None = None) -> int:
    """古いコマンド textbook の入口。移るあいだだけ残す（ADR 0075・#444）。"""
    message = "textbook コマンドは evertome に名前が変わりました。evertome を使ってください。"
    print(message, file=sys.stderr)
    return main(argv)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="evertome", description="Evertome")
    commands = parser.add_subparsers(dest="command", required=True)
    serve_parser = commands.add_parser("serve", help="画面のサーバーを動かす")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8765)
    serve_parser.add_argument(
        "--allow-host",
        action="append",
        default=[],
        help="127.0.0.1・localhost のほかに受け付ける名前（Tailscale の名前など。何度でも）",
    )
    serve_parser.add_argument(
        "--with-worker",
        action="store_true",
        help="仕事を動かすワーカーも、このサーバーの中で動かす（ワーカーを別に常駐させないとき）",
    )
    worker_parser = commands.add_parser("worker", help="仕事（長い処理）を動かすワーカーを動かす")
    worker_parser.add_argument("--poll", type=float, default=0.5, help="列を見る間（秒）")
    launchd_parser = commands.add_parser("launchd", help="画面のサーバーとワーカーを常駐させる設定")
    launchd_parser.add_argument("--write", action="store_true")
    commands.add_parser("books", help="本の一覧")
    loop_parser = commands.add_parser("loop", help="1 冊のループを動かす")
    loop_parser.add_argument("--book", type=Path, required=True)
    loop_parser.add_argument("action", choices=["run", "daemon", "status", "check"])
    loop_parser.add_argument(
        "--simulate", action="store_true", help="作り物のセッションで動かす（利用枠を使わない）"
    )
    loop_parser.add_argument("--simulate-step", type=float, default=default_simulate_step())
    loop_parser.add_argument(
        "--graph", choices=sorted(PHASE_LABELS), help="動かすグラフ（なければ本の状態で決める）"
    )
    chapter_parser = commands.add_parser("chapter", help="1 章の書き出しと機械の検査")
    chapter_parser.add_argument("--book", type=Path, required=True)
    chapter_parser.add_argument("chapter_id")
    web_parser = commands.add_parser("web", help="ビルドした画面（git に入れない。#495）")
    web_commands = web_parser.add_subparsers(dest="web_command", required=True)
    web_commands.add_parser("install", help="ソースに合う画面を Release から受け取って入れる")
    openapi_parser = commands.add_parser("openapi", help="API の約束を api/openapi.json に書き出す")
    openapi_parser.add_argument("--check", action="store_true", help="書き出さずに、差があれば 1")
    schemas_parser = commands.add_parser(
        "contract-schemas", help="基盤どうしの約束の JSON Schema を contracts/ に書き出す"
    )
    schemas_parser.add_argument("--check", action="store_true", help="書き出さずに、差があれば 1")
    arguments = parser.parse_args(argv)
    configure_span_files()  # エンジンの記録の置き場（#504）

    logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(message)s")
    if arguments.command in ("serve", "loop", "worker"):
        configure_telemetry({"serve": "server"}.get(arguments.command, arguments.command))
    if arguments.command == "serve":
        return serve(
            arguments.host, arguments.port, tuple(arguments.allow_host), arguments.with_worker
        )
    if arguments.command == "worker":
        return run_worker(arguments.poll)
    if arguments.command == "launchd":
        return write_server_launchd(arguments.write)
    if arguments.command == "books":
        for book in Library().books():
            mark = "（作り物）" if book.simulate else ""
            print(f"{book.id:<32} {book.name}{mark}")
        return 0
    if arguments.command == "chapter":
        return chapter(arguments.book, arguments.chapter_id)
    if arguments.command == "web":
        return install_web()
    if arguments.command == "openapi":
        return write_openapi(arguments.check)
    if arguments.command == "contract-schemas":
        from evertome.entrypoints.contract_schemas import write_contract_schemas

        return write_contract_schemas(arguments.check)
    return loop(arguments)


def chapter(root: Path, chapter_id: str) -> int:
    from evertome.generation.application.checks import machine_check

    problems = machine_check(open_book(root.resolve()), chapter_id)
    if problems:
        print(f"{chapter_id}：機械の検査で {len(problems)} 件")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(f"{chapter_id}：機械の検査は通った（2 つの検査役の判定はまだ）")
    return 0


def loop(arguments: argparse.Namespace) -> int:
    app = book_app(arguments.book, arguments.graph)
    if arguments.action == "status":
        for run in RunReader(app.settings.runs_dir).list_runs()[:20]:
            print(f"{run['run_id']:<40} {run['status']:<10} {run.get('outcome') or ''}")
        return 0
    runner = make_runner(app, arguments.simulate, arguments.simulate_step)
    if arguments.action == "check":
        runner.preflight(app.entry_graph)
        print("検査を通りました")
        return 0
    # ループの前後で本のバージョンを記録する（画面で直したことも、ここで残る。#86）
    services = open_book(app.project_root.resolve())
    record_version(services, loop_started_message(app.entry_graph))
    try:
        if arguments.action == "daemon":
            return run_daemon(app, runner)
        return print_report(asyncio.run(runner.start(app.entry_graph, app.initial_context())))
    finally:
        record_version(services, loop_stopped_message(app.entry_graph))


def write_openapi(check: bool) -> int:
    from evertome.entrypoints.openapi_document import (
        OPENAPI_PATH,
        openapi_document,
        render_openapi,
    )

    rendered = render_openapi(openapi_document())
    current = OPENAPI_PATH.read_text(encoding="utf-8") if OPENAPI_PATH.exists() else ""
    if check:
        if rendered != current:
            print(
                f"{OPENAPI_PATH} がコードと合っていません。"
                "uv run evertome openapi で書き出してください"
            )
            return 1
        print("API の約束は今のコードと合っています")
        return 0
    OPENAPI_PATH.parent.mkdir(parents=True, exist_ok=True)
    OPENAPI_PATH.write_text(rendered, encoding="utf-8")
    print(f"書きました：{OPENAPI_PATH}")
    return 0


WEB_BUILD_MESSAGES = {
    "installed": "ソースに合う画面を Release から受け取って入れました",
    "current": "画面はソースに合っています",
    "local-build": (
        "手元でビルドした画面（clients/web/dist）を配ります（Release から受け取るなら dist を消す）"
    ),
    "unavailable": (
        "ソースに合う画面がまだ Release にありません"
        "（CI のビルドを待つか、clients/web で npm run build）"
    ),
    "broken": "Release の画面のビルドが壊れていました",
    "no-source": "git の外なので、画面のソースの印が分かりません",
}


def install_web() -> int:
    result = ensure_web_build()
    print(WEB_BUILD_MESSAGES[result])
    return 0 if result in ("installed", "current", "local-build") else 1


def serve(
    host: str, port: int, allowed_hosts: tuple[str, ...] = (), with_worker: bool = False
) -> int:
    import uvicorn

    from evertome.entrypoints.api.app import create_app
    from evertome.entrypoints.api.security import RequestGuard

    # 画面は git に入れないので、ソースに合うビルドを受け取ってから配る（#495）。
    # 受け取れなくてもサーバーは動かす（前の画面のまま。API は使える）
    logger.info(WEB_BUILD_MESSAGES[ensure_web_build()])
    library = Library()
    from evertome.entrypoints.model_catalog import discover

    app = create_app(
        library,
        make_supervisor(library),
        guard=RequestGuard(port, extra_hosts=allowed_hosts),
        open_book=open_book,
        delivery=make_delivery(library.books_dir),
        agent_login=make_login(),
        backup_repositories=make_backup_repositories(),
        evaluations=make_evaluations(library.books_dir),
        job_queue=make_job_queue(library.books_dir),
        inline_worker=with_worker,
        lab_file=lab_file,
        **make_access(library.books_dir),
    )
    app.state.api.discover = discover
    print(f"画面：http://{host}:{port}（本の置き場所：{library.books_dir}）")
    uvicorn.run(app, host=host, port=port, log_level="warning")
    return 0


def run_worker(poll_seconds: float) -> int:
    """仕事の列を見て、仕事を動かす（#270）。道具を更新したら、手の空いたときに止まる。

    launchd がいつでも起こし直すので、止まると新しいコードで起き上がる。SIGTERM（launchctl の
    bootout・kickstart -k）を受けたら、動いている仕事を失敗にして止まる。
    """
    from evertome.entrypoints.worker import JobDeps, clear_stale_busy_marks, make_worker

    library = Library()
    supervisor = make_supervisor(library)
    deps = JobDeps(
        library,
        open_book,
        supervisor,
        make_delivery(library.books_dir),
        make_backup_repositories(),
        make_evaluations(library.books_dir),
    )
    clear_stale_busy_marks(deps)
    worker = make_worker(deps, make_job_queue(library.books_dir))
    started_at = time.time()
    worker.stop_when_idle = lambda: supervisor.code_changed_since(started_at)
    print(f"ワーカー：{worker.worker_id}（本の置き場所：{library.books_dir}）")

    async def main_loop() -> None:
        task = asyncio.current_task()
        assert task is not None
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, task.cancel)
        try:
            await worker.run_forever(poll_seconds)
        except asyncio.CancelledError:
            logger.info("ワーカーを止めました（SIGTERM）")

    asyncio.run(main_loop())
    return 0


def launchd_plists() -> dict[str, str]:
    """常駐させるもの（画面のサーバーとワーカー）の plist。どちらも落ちたら、いつでも起こし直す。"""
    log_directory = REPOSITORY / "logs"
    python = os.path.normpath(Path(sys.executable).absolute())

    def plist(label: str, command: str, log_name: str, process_type: ProcessType) -> str:
        return render_launchd_plist(
            label,
            [python, "-m", "evertome", command],
            REPOSITORY,
            log_directory,
            log_name,
            current_path_env(),
            keep_alive_always=True,
            process_type=process_type,
        )

    return {
        SERVER_LABEL: plist(SERVER_LABEL, "serve", "server", "Interactive"),
        # ワーカーは人が待つ仕事（要件定義の返事など）を動かすので、絞られすぎない Standard にする
        WORKER_LABEL: plist(WORKER_LABEL, "worker", "worker", "Standard"),
    }


def write_server_launchd(write: bool) -> int:
    """書き出さなければ、画面のサーバーの plist を見せる。書き出すときは、ワーカーの分も書く。"""
    plists = launchd_plists()
    if not write:
        print(plists[SERVER_LABEL])
        return 0
    (REPOSITORY / "logs").mkdir(parents=True, exist_ok=True)
    for label, text in plists.items():
        target = Path.home() / "Library" / "LaunchAgents" / f"{label}.plist"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        print(f"書きました：{target}")
        print(f"  有効にする：launchctl bootstrap gui/$(id -u) {target}")
        print(f"  再起動：    launchctl kickstart -k gui/$(id -u)/{label}")
        print(f"  止める：    launchctl bootout gui/$(id -u)/{label}")
    legacy = Path.home() / "Library" / "LaunchAgents" / f"{LEGACY_SERVER_LABEL}.plist"
    if legacy.exists():
        legacy.unlink()
        print(f"古い登録のファイルを消しました：{legacy}")
        print(f"古い登録を外す：launchctl bootout gui/$(id -u)/{LEGACY_SERVER_LABEL}")
    print("（ProcessType などを変えたら kickstart でなく bootout して bootstrap し直す）")
    return 0
