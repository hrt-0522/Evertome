"""ループ 1 つぶんの組み立て（DomainApp）と、動かすための関数。

使う側は「登録簿を作る関数」と設定を渡すだけで、
新しく始める・続きから動かす・常駐して再開する、ができる。
実行器（Runner）に渡す部品（エージェントを動かす口・通知）は
entrypoints/bootstrap.py が組み立てる。

常駐（daemon）は、入口のグラフのいちばん新しい実行を見て、次のどれかをする。
- 終わっていない（running・waiting・paused・stopped）→ 続きから動かす
- 実行がまだない → 新しく始める
- 終わった（completed）・失敗した（failed）→ 何もしない（失敗は通知する）
"""

import asyncio
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from textbook_creator.workflow.model import Registry
from textbook_creator.workflow.runtime import Runner, RunnerSettings, RunReport
from textbook_creator.workflow.runtime.reader import RunReader
from textbook_creator.workflow.runtime.runner import GraphVersionChanged


@dataclass(frozen=True)
class SimulatedRequest:
    """作り物の役に渡すもの：役の出力の形（output_format）と、作業の場所（cwd）。

    SDK の設定（ClaudeAgentOptions）のうち、作り物の役が使う 2 つだけを、
    entrypoints/bootstrap.py が写して渡す。
    """

    output_format: dict[str, Any] | None
    cwd: str | Path | None


# 作り物のセッションで、構造化した出力を返す役の出力を作る関数。
# SimulatedRequest・prompt と、本 1 冊ぶんの差し込み（bootstrap の open_book）を受け取る
SimulationResponder = Callable[[SimulatedRequest, str, Any], Any]


RESUMABLE = ("running", "waiting", "paused", "stopped")


@dataclass(frozen=True)
class DaemonAction:
    kind: Literal["resume", "start", "done", "failed"]
    run_id: str | None = None


def decide_daemon_action(runs: list[dict[str, Any]], graph: str) -> DaemonAction:
    """runs は新しい順（RunReader.list_runs の形）。"""
    for run in runs:
        if run.get("graph") != graph:
            continue
        status = run.get("status")
        if status in RESUMABLE:
            return DaemonAction("resume", run["run_id"])
        if status == "failed":
            return DaemonAction("failed", run["run_id"])
        return DaemonAction("done", run["run_id"])
    return DaemonAction("start")


@dataclass(frozen=True)
class DomainApp:
    name: str
    project_root: Path
    build_registry: Callable[[], Registry]
    settings: RunnerSettings
    entry_graph: str
    initial_context: Callable[[], dict[str, Any]] = dict
    # 作り物のセッションで動かすとき、構造化した出力を返す役の出力を作る
    simulation_responder: SimulationResponder | None = None
    # コードを更新してグラフのバージョンが変わったとき、新しい実行で始め直してよいグラフ
    # （進み具合を実行の外に持っていて、始め直しても終えた仕事を繰り返さないもの）
    fresh_on_version_change: frozenset[str] = frozenset()


def print_report(report: RunReport) -> int:
    print(f"実行 {report.run_id}：{report.status}", end="")
    print(f"（終わり：{report.outcome}）" if report.outcome else "")
    if report.error:
        print(f"エラー：{report.error}", file=sys.stderr)
    return 0 if report.status in ("completed", "stopped", "paused") else 1


def restart_after_version_change(
    app: DomainApp, runner: Runner, run_id: str, reason: str
) -> RunReport | None:
    """バージョンが変わって続きから動かせない実行を閉じ、始め直してよいグラフなら新しい実行を始める。

    閉じないと、見回りが同じ実行を続きから動かそうとして失敗し続ける。
    """
    record = runner.store.load_run(run_id)
    restart = record.graph in app.fresh_on_version_change
    record.status = "stopped" if restart else "failed"
    record.error = reason + ("（新しい実行で始め直した）" if restart else "")
    runner.store.save_run(record)
    print(record.error)
    if not restart:
        runner.notifier.notify(
            f"{app.name}：コードの更新で続きから動かせない実行があります",
            f"{run_id}：{reason}",
            run_id,
        )
        return None
    print("新しい実行として始めます")
    return asyncio.run(runner.start(record.graph, app.initial_context()))


def run_daemon(app: DomainApp, runner: Runner) -> int:
    """続きがあれば再開し、なければ始める。終わっていれば何もしない。"""
    runs = RunReader(app.settings.runs_dir).list_runs()
    action = decide_daemon_action(runs, app.entry_graph)
    if action.kind == "resume":
        print(f"実行 {action.run_id} を続きから動かします")
        try:
            report = asyncio.run(runner.resume(action.run_id or ""))
        except GraphVersionChanged as error:
            report = restart_after_version_change(app, runner, action.run_id or "", str(error))
            if report is None:
                return 0
    elif action.kind == "start":
        print("実行がないので、新しく始めます")
        report = asyncio.run(runner.start(app.entry_graph, app.initial_context()))
    elif action.kind == "failed":
        runner.notifier.notify(
            f"{app.name}：失敗した実行があります",
            f"{action.run_id} を確かめてから、もう一度始めてください",
            action.run_id,
        )
        return 0
    else:
        print(f"実行 {action.run_id} は終わっています")
        return 0
    print_report(report)
    return 0
