"""本 1 冊ぶんの、ループの組み立て（エンジンに渡す DomainApp）。

グラフは 4 つ：計画（plan）、実行（write）、仕上げ（finish）、修正（revise）。ライフサイクルは
要件定義 → 計画 → 実行 → 仕上げ → 完成 → 修正。計画・実行・仕上げは画面の Start で始める
（人が設計書や報告を見てから次へ進めるように、前のフェーズが終わっても次は自動で始めない）。
Start が始めるのは next_graph が決めるグラフ：確定した設計書がない、または要件書が設計書より
新しければ計画。これからの章があれば実行。まだ仕上げていなければ仕上げ。仕上げたあとは修正
（実行と仕上げには戻らない。#41）。
修正だけは、完成のあとに採用した項目があれば、画面のサーバーの見回りが自動で始める
（book.json の auto_revise。既定はオン）。
"""

from functools import partial
from typing import Any

from evertome.contracts.evaluation import BOOK_ID, CONFIG_VERSION
from evertome.generation.application import requirements_change, review_returns
from evertome.generation.application.config_version import record_config
from evertome.generation.application.loops import DomainApp, SimulatedRequest
from evertome.generation.application.phases.finish import nodes as finish_nodes
from evertome.generation.application.phases.finish import simulated as finish_simulated
from evertome.generation.application.phases.finish.graphs import GRAPHS as FINISH_GRAPHS
from evertome.generation.application.phases.finish.roles import make_roles as make_finish_roles
from evertome.generation.application.phases.plan import nodes as plan_nodes
from evertome.generation.application.phases.plan import simulated as plan_simulated
from evertome.generation.application.phases.plan.graphs import PLAN
from evertome.generation.application.phases.plan.roles import make_roles as make_plan_roles
from evertome.generation.application.phases.revise import nodes as revise_nodes
from evertome.generation.application.phases.revise import simulated as revise_simulated
from evertome.generation.application.phases.revise.graphs import GRAPHS as REVISE_GRAPHS
from evertome.generation.application.phases.revise.roles import make_roles as make_revise_roles
from evertome.generation.application.phases.write import nodes as write_nodes
from evertome.generation.application.phases.write import simulated as write_simulated
from evertome.generation.application.phases.write.graphs import GRAPHS as WRITE_GRAPHS
from evertome.generation.application.phases.write.roles import make_roles as make_write_roles
from evertome.generation.application.revisions import (
    import_set_aside_chapters,
    release_held_items,
)
from evertome.generation.application.services import BookServices, settings_of
from evertome.generation.application.validation import with_feedback
from evertome.generation.domain.models import resolve_models
from evertome.workflow import Registry, RunnerSettings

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


def writing_finished(services: BookServices) -> bool:
    """実行フェーズで、これからの章がない（全章が合格か要確認）。表紙の本文も書き終えている（#80）。

    表紙の工程より前に実行を終えた本（表紙の設計の印がない）は、表紙を待たない。
    その本の表紙は、修正項目の「章を書き直す」で書く。
    """
    progress = services.progress.progress()
    if progress is None or progress.counts()["todo"] != 0:
        return False
    if any(page.status == "todo" for page in progress.appendices):
        return False
    cover = progress.cover
    return cover.status != "todo" or cover.plan_digest == ""


def has_accepted_revisions(services: BookServices) -> bool:
    return services.revisions.next_accepted() is not None


def has_revision_work(services: BookServices) -> bool:
    """直すループの仕事があるか（採用した項目か、振り分け役がまだ見ていない候補）。"""
    store = services.revisions
    return store.next_accepted() is not None or bool(store.unjudged())


def nothing_written(services: BookServices) -> bool:
    """計画の未解決だけを理由に、すべての章が執筆前に止まっている。"""
    progress = services.progress.progress()
    return bool(
        progress
        and progress.chapters
        and all(review_returns.awaiting_plan(chapter) for chapter in progress.chapters)
    )


def next_graph(services: BookServices, judged_by: str = "") -> str:
    """Start が始めるグラフ。judged_by の実行が検査したばかりの章は、検査し直しに数えない。"""
    design = services.plan.latest_design()
    if design is None:
        return PLAN_GRAPH
    if requirements_change.replans(services):
        # 要件書が変わり、人が計画からやり直すを選んだ（記録のない古い変更も）。
        # 見積もり中・選ぶ前は、要件の変更がないときと同じフェーズを続ける（#62）
        return PLAN_GRAPH
    if review_returns.pending(services, design):
        return PLAN_GRAPH
    progress = services.progress.progress()
    if (
        progress
        and progress.design_version != f"v{design['version']:03d}"
        and any(
            c.review_return.get("state") == "approved" or review_returns.awaiting_plan(c)
            for c in progress.pages()
        )
    ):
        return WRITE_GRAPH
    if not writing_finished(services) or review_returns.rejudgeable(
        services, design, judged_by=judged_by
    ):
        return WRITE_GRAPH
    if nothing_written(services):
        return PLAN_GRAPH
    if not services.finish.completed():
        return FINISH_GRAPH
    return REVISE_GRAPH


def starting_graph(services: BookServices) -> str:
    """人が Start を押したら始めるグラフ。

    仕上げが済んだ本を自動では戻さない。止めた原因（道具・台帳）が直った章が残っていて、
    修正の仕事がなければ、Start でその章からやり直す。
    """
    upcoming = next_graph(services)
    if upcoming != REVISE_GRAPH or has_revision_work(services):
        return upcoming
    design = services.plan.latest_design() or {}
    if review_returns.pending(services, design, after_finish=True):
        return PLAN_GRAPH
    if review_returns.rejudgeable(services, design, after_finish=True):
        return WRITE_GRAPH
    return upcoming


def replanned(services: BookServices, run_id: str) -> bool:
    """その計画が、受け持った章に結果を残したか。残した章はもう戻せないので、次は別の章になる。"""
    progress = services.progress.progress()
    return any(
        entry.get("run") == run_id
        for chapter in (progress.chapters if progress else [])
        for entry in chapter.review_return.get("history", [])[-1:]
    )


def following(services: BookServices, graph: str, status: str, run_id: str = "") -> str | None:
    """通常運用と検証で共有する、完走したグラフからの自動遷移。"""
    if status != "completed" or review_returns.stopped(services):
        return None
    upcoming = next_graph(services, judged_by=run_id if graph == WRITE_GRAPH else "")
    if graph == WRITE_GRAPH and nothing_written(services):
        return None  # 同じ計画を自動で繰り返さない。人が始めたら計画からやり直す
    if graph == REVISE_GRAPH and (
        upcoming != PLAN_GRAPH
        or not settings_of(services).auto_revise
        or not review_returns.pending(services, services.plan.latest_design() or {})
    ):
        return None
    next_replan = (
        graph == PLAN_GRAPH
        and review_returns.pending(services, services.plan.latest_design() or {})
        and replanned(services, run_id)
    )
    judge_again = (
        graph == WRITE_GRAPH
        and writing_finished(services)
        and review_returns.rejudgeable(
            services, services.plan.latest_design() or {}, judged_by=run_id
        )
    )
    if (upcoming == graph and not next_replan and not judge_again) or upcoming == REVISE_GRAPH:
        return None
    if requirements_change.needs_assessment(services) and not requirements_change.replans(services):
        return None
    return upcoming


def automatic_revision(services: BookServices) -> bool:
    """仕上げ後、保留章の取り込みも運用と検証で同じ条件にする。"""
    if (
        not settings_of(services).auto_revise
        or review_returns.stopped(services)
        or requirements_change.needs_assessment(services)
        or next_graph(services) != REVISE_GRAPH
    ):
        return False
    import_set_aside_chapters(services)
    release_held_items(services)
    return has_revision_work(services)


def domain_view(services: BookServices) -> dict[str, Any]:
    return (
        revise_nodes.domain_view(services)
        or finish_nodes.domain_view(services)
        or write_nodes.domain_view(services)
        or plan_nodes.domain_view(services)
    )


def build_registry(services: BookServices) -> Registry:
    registry = Registry(domain_view=partial(domain_view, services))
    plan_nodes.register(registry)
    write_nodes.register(registry)
    finish_nodes.register(registry)
    revise_nodes.register(registry)
    models = resolve_models(settings_of(services))  # 本ごとのモデルの組み合わせ（#521）
    roles = [
        *make_plan_roles(models),
        *make_write_roles(models),
        *make_finish_roles(models),
        *make_revise_roles(models),
    ]
    for role in roles:
        registry.add_role(with_feedback(role))
    for graph in (PLAN, *WRITE_GRAPHS, *FINISH_GRAPHS, *REVISE_GRAPHS):
        registry.add_graph(graph)
    return registry


def respond(options: SimulatedRequest, prompt: str, services: BookServices) -> Any:
    """作り物のセッションで、構造化した出力を返す役の出力を作る（形の名前で選ぶ）。"""
    title = (options.output_format or {}).get("schema", {}).get("title", "")
    if title in write_simulated.RESPONDERS:
        return write_simulated.RESPONDERS[title](options, prompt, services)
    if title in finish_simulated.RESPONDERS:
        return finish_simulated.RESPONDERS[title](options, prompt, services)
    if title in revise_simulated.RESPONDERS:
        return revise_simulated.RESPONDERS[title](options, prompt, services)
    return plan_simulated.respond(options, prompt, services)


def make_app(services: BookServices, graph: str | None = None) -> DomainApp:
    """本 1 冊ぶんのループ。

    services は entrypoints/bootstrap.py の open_book で、解決したパスで開いたもの。
    """
    paths = services.paths
    root = paths.root
    config = record_config(services)  # 設定のバージョン（約束 1。#512）
    return DomainApp(
        name="textbook",
        project_root=root,
        build_registry=partial(build_registry, services),
        settings=RunnerSettings(
            runs_dir=paths.runs_dir,
            stop_file=paths.stop_file,
            trace_context_keys=("round", "current_part", "chapter_id", "attempt", "revision_id"),
            notification_title="Evertome",
            run_attributes={BOOK_ID: root.name, CONFIG_VERSION: config.version},
        ),
        entry_graph=graph or next_graph(services),
        simulation_responder=respond,
        # 実行と修正は進み具合を本のフォルダに持っているので、始め直しても
        # 終えた章・項目は繰り返さない
        fresh_on_version_change=frozenset({WRITE_GRAPH, REVISE_GRAPH}),
    )
