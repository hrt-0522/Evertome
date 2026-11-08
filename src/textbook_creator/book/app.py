"""本 1 冊ぶんの、ループの組み立て（エンジンに渡す DomainApp）。

グラフは 2 つ：計画（plan）と実行（write）。どちらも画面の Start で始める（人が設計書を見てから
実行を始められるように、計画が終わっても実行は自動で始めない）。Start が始めるのは next_graph が
決めるグラフ：確定した設計書がない、または要件書が設計書より新しければ計画、そうでなければ実行。
"""

from functools import partial
from pathlib import Path
from typing import Any

from claude_agent_sdk import ClaudeAgentOptions

from textbook_creator.book.plan import nodes as plan_nodes
from textbook_creator.book.plan import simulated as plan_simulated
from textbook_creator.book.plan.graphs import PLAN
from textbook_creator.book.plan.roles import make_roles as make_plan_roles
from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.requirements import IntakeStore
from textbook_creator.book.workspace import BookPaths
from textbook_creator.book.write import nodes as write_nodes
from textbook_creator.book.write import simulated as write_simulated
from textbook_creator.book.write.graphs import GRAPHS as WRITE_GRAPHS
from textbook_creator.book.write.roles import make_roles as make_write_roles
from textbook_creator.engine import DomainApp, Registry, RunnerSettings

PLAN_GRAPH = "plan"
WRITE_GRAPH = "write"
PHASE_LABELS = {PLAN_GRAPH: "計画", WRITE_GRAPH: "実行"}


def next_graph(root: Path) -> str:
    """Start が始めるグラフ。"""
    paths = BookPaths(root)
    design = PlanStore(paths).latest_design()
    if design is None:
        return PLAN_GRAPH
    versions = IntakeStore(paths.requirements_dir).versions()
    if versions and versions[-1].number > int(design.get("requirements_version", 0)):
        return PLAN_GRAPH  # 要件書が変わったので、計画からやり直す
    return WRITE_GRAPH


def domain_view(root: Path) -> dict[str, Any]:
    return write_nodes.domain_view(root) or plan_nodes.domain_view(root)


def build_registry(root: Path) -> Registry:
    registry = Registry(domain_view=partial(domain_view, root))
    plan_nodes.register(registry)
    write_nodes.register(registry)
    for role in [*make_plan_roles(), *make_write_roles()]:
        registry.add_role(role)
    for graph in (PLAN, *WRITE_GRAPHS):
        registry.add_graph(graph)
    return registry


def respond(options: ClaudeAgentOptions, prompt: str) -> Any:
    """作り物のセッションで、構造化した出力を返す役の出力を作る（形の名前で選ぶ）。"""
    title = (options.output_format or {}).get("schema", {}).get("title", "")
    if title in write_simulated.RESPONDERS:
        return write_simulated.RESPONDERS[title](options, prompt)
    return plan_simulated.respond(options, prompt)


def make_app(root: Path, graph: str | None = None) -> DomainApp:
    root = root.resolve()
    paths = BookPaths(root)
    return DomainApp(
        name="textbook",
        project_root=root,
        build_registry=partial(build_registry, root),
        settings=RunnerSettings(
            runs_dir=paths.runs_dir,
            stop_file=paths.stop_file,
            trace_context_keys=("round", "current_part", "chapter_id", "attempt"),
            notification_title="Textbook Creator",
        ),
        entry_graph=graph or next_graph(root),
        simulation_responder=respond,
    )
