"""ループ 1 つぶんの組み立て（DomainApp）と、動かすための関数。

使う側は「登録簿を作る関数」と設定を渡すだけで、
新しく始める・続きから動かす・常駐して再開する、ができる。
"""

import asyncio
import sys
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from textbook_creator.engine.agents import AgentNodeExecutor
from textbook_creator.engine.agents.simulated import SimulatedSession, StructuredResponder
from textbook_creator.engine.daemon import decide_daemon_action
from textbook_creator.engine.model import Registry
from textbook_creator.engine.runtime import Runner, RunnerSettings, RunReport
from textbook_creator.engine.runtime.reader import RunReader


@dataclass(frozen=True)
class DomainApp:
    name: str
    project_root: Path
    build_registry: Callable[[], Registry]
    settings: RunnerSettings
    entry_graph: str
    initial_context: Callable[[], dict[str, Any]] = dict
    # 作り物のセッションで動かすとき、構造化した出力を返す役の出力を作る
    simulation_responder: StructuredResponder | None = None


def make_runner(app: DomainApp, simulate: bool = False, simulate_step: float = 0.4) -> Runner:
    registry = app.build_registry()
    settings = app.settings
    if settings.notification_title is None:
        settings = replace(settings, notification_title=app.name)
    if simulate:
        session = SimulatedSession(app.simulation_responder, simulate_step)
        executor = AgentNodeExecutor(app.project_root, session_runner=session)
    else:
        executor = AgentNodeExecutor(app.project_root)
    return Runner(registry, app.project_root, settings, agent_executor=executor)


def print_report(report: RunReport) -> int:
    print(f"実行 {report.run_id}：{report.status}", end="")
    print(f"（終わり：{report.outcome}）" if report.outcome else "")
    if report.error:
        print(f"エラー：{report.error}", file=sys.stderr)
    return 0 if report.status in ("completed", "stopped", "paused") else 1


def run_daemon(app: DomainApp, runner: Runner) -> int:
    """続きがあれば再開し、なければ始める。終わっていれば何もしない。"""
    runs = RunReader(app.settings.runs_dir).list_runs()
    action = decide_daemon_action(runs, app.entry_graph)
    if action.kind == "resume":
        print(f"実行 {action.run_id} を続きから動かします")
        report = asyncio.run(runner.resume(action.run_id or ""))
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
