"""本 1 冊ぶんの、ループの組み立て（エンジンに渡す DomainApp）。

グラフは 4 つ：計画（plan）、実行（write）、仕上げ（finish）、修正（revise）。ライフサイクルは
要件定義 → 計画 → 実行 → 仕上げ → 完成 → 修正。計画・実行・仕上げは画面の Start で始める
（人が設計書や報告を見てから次へ進めるように、前のフェーズが終わっても次は自動で始めない）。
Start が始めるのは next_graph が決めるグラフ：確定した設計書がない、または要件書が設計書より
新しければ計画。これからの章があれば実行。仕上げて人が完成にするまでは仕上げ。完成のあとは修正。
修正だけは、完成のあとに採用した項目があれば、画面のサーバーの見回りが自動で始める
（book.json の auto_revise。既定はオン）。
"""

from functools import partial
from pathlib import Path
from typing import Any

from claude_agent_sdk import ClaudeAgentOptions

from textbook_creator.adapters.storage.conversations import IntakeStore
from textbook_creator.adapters.storage.finish import finish_completed
from textbook_creator.adapters.storage.plan import PlanStore
from textbook_creator.adapters.storage.progress import WriteStore
from textbook_creator.adapters.storage.revisions import RevisionStore
from textbook_creator.application.loops import DomainApp
from textbook_creator.application.phases.finish import nodes as finish_nodes
from textbook_creator.application.phases.finish import simulated as finish_simulated
from textbook_creator.application.phases.finish.graphs import GRAPHS as FINISH_GRAPHS
from textbook_creator.application.phases.finish.roles import make_roles as make_finish_roles
from textbook_creator.application.phases.plan import nodes as plan_nodes
from textbook_creator.application.phases.plan import simulated as plan_simulated
from textbook_creator.application.phases.plan.graphs import PLAN
from textbook_creator.application.phases.plan.roles import make_roles as make_plan_roles
from textbook_creator.application.phases.revise import nodes as revise_nodes
from textbook_creator.application.phases.revise import simulated as revise_simulated
from textbook_creator.application.phases.revise.graphs import GRAPHS as REVISE_GRAPHS
from textbook_creator.application.phases.revise.roles import make_roles as make_revise_roles
from textbook_creator.application.phases.write import nodes as write_nodes
from textbook_creator.application.phases.write import simulated as write_simulated
from textbook_creator.application.phases.write.graphs import GRAPHS as WRITE_GRAPHS
from textbook_creator.application.phases.write.roles import make_roles as make_write_roles
from textbook_creator.domain.layout import BookPaths
from textbook_creator.workflow import Registry, RunnerSettings

PLAN_GRAPH = "plan"


WRITE_GRAPH = "write"


FINISH_GRAPH = "finish"


REVISE_GRAPH = "revise"


PHASE_LABELS = {
    PLAN_GRAPH: "計画",
    WRITE_GRAPH: "実行",
    FINISH_GRAPH: "仕上げ",
    REVISE_GRAPH: "修正",
}


def writing_finished(root: Path) -> bool:
    """実行フェーズで、これからの章がない（全章が合格か要確認）。"""
    progress = WriteStore(BookPaths(root)).progress()
    return progress is not None and progress.counts()["todo"] == 0


def has_accepted_revisions(root: Path) -> bool:
    return RevisionStore(BookPaths(root)).next_accepted() is not None


def has_revision_work(root: Path) -> bool:
    """直すループの仕事があるか（採用した項目か、振り分け役がまだ見ていない候補）。"""
    store = RevisionStore(BookPaths(root))
    return store.next_accepted() is not None or bool(store.unjudged())


def next_graph(root: Path) -> str:
    """Start が始めるグラフ。"""
    paths = BookPaths(root)
    design = PlanStore(paths).latest_design()
    if design is None:
        return PLAN_GRAPH
    versions = IntakeStore(paths.requirements_dir).versions()
    if versions and versions[-1].number > int(design.get("requirements_version", 0)):
        return PLAN_GRAPH  # 要件書が変わったので、計画からやり直す
    if not writing_finished(root):
        return WRITE_GRAPH
    if not finish_completed(paths):
        return FINISH_GRAPH
    return REVISE_GRAPH


def domain_view(root: Path) -> dict[str, Any]:
    return (
        revise_nodes.domain_view(root)
        or finish_nodes.domain_view(root)
        or write_nodes.domain_view(root)
        or plan_nodes.domain_view(root)
    )


def build_registry(root: Path) -> Registry:
    registry = Registry(domain_view=partial(domain_view, root))
    plan_nodes.register(registry)
    write_nodes.register(registry)
    finish_nodes.register(registry)
    revise_nodes.register(registry)
    roles = [*make_plan_roles(), *make_write_roles(), *make_finish_roles(), *make_revise_roles()]
    for role in roles:
        registry.add_role(role)
    for graph in (PLAN, *WRITE_GRAPHS, *FINISH_GRAPHS, *REVISE_GRAPHS):
        registry.add_graph(graph)
    return registry


def respond(options: ClaudeAgentOptions, prompt: str) -> Any:
    """作り物のセッションで、構造化した出力を返す役の出力を作る（形の名前で選ぶ）。"""
    title = (options.output_format or {}).get("schema", {}).get("title", "")
    if title in write_simulated.RESPONDERS:
        return write_simulated.RESPONDERS[title](options, prompt)
    if title in finish_simulated.RESPONDERS:
        return finish_simulated.RESPONDERS[title](options, prompt)
    if title in revise_simulated.RESPONDERS:
        return revise_simulated.RESPONDERS[title](options, prompt)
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
        # 実行と修正は進み具合を本のフォルダに持っているので、始め直しても
        # 終えた章・項目は繰り返さない
        fresh_on_version_change=frozenset({WRITE_GRAPH, REVISE_GRAPH}),
    )
