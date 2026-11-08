"""本 1 冊ぶんの、ループの組み立て（エンジンに渡す DomainApp）。"""

from functools import partial
from pathlib import Path

from textbook_creator.book.plan import nodes as plan_nodes
from textbook_creator.book.plan.graphs import PLAN
from textbook_creator.book.plan.roles import make_roles
from textbook_creator.book.plan.simulated import respond
from textbook_creator.book.workspace import BookPaths
from textbook_creator.engine import DomainApp, Registry, RunnerSettings

ENTRY_GRAPH = "plan"


def build_registry(root: Path) -> Registry:
    registry = Registry(domain_view=partial(plan_nodes.domain_view, root))
    plan_nodes.register(registry)
    for role in make_roles():
        registry.add_role(role)
    registry.add_graph(PLAN)
    return registry


def make_app(root: Path) -> DomainApp:
    root = root.resolve()
    paths = BookPaths(root)
    return DomainApp(
        name="textbook",
        project_root=root,
        build_registry=partial(build_registry, root),
        settings=RunnerSettings(
            runs_dir=paths.runs_dir,
            stop_file=paths.stop_file,
            trace_context_keys=("round", "current_part"),
            notification_title="Textbook Creator",
        ),
        entry_graph=ENTRY_GRAPH,
        simulation_responder=respond,
    )
