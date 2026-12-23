"""仕上げの役：一貫性レビュー（部ごと・全体）、図のレビュー、仕上げエージェント。

レビュー役は読む道具だけを持ち、指摘を構造化した出力で返す。受け取る関数が finish/reviews/ に書く。
仕上げエージェントは原稿と図だけを書き、指摘ごとの結果を返す。
"""

from pathlib import Path
from typing import Any

from pydantic import BaseModel

from evertome.common.files import read_json, write_json_atomic
from evertome.generation.application.agents import (
    READ_TOOLS,
    ROLE_DEFAULTS,
    check_command,
    design_of,
    ledger_text,
    receives,
    screen_edits,
    writer_tools,
)
from evertome.generation.application.agents import reviewer_protected as phase_reviewer_protected
from evertome.generation.application.phases.finish import prompts
from evertome.generation.application.phases.finish.nodes import (
    record_batch,
    review_name,
    review_path,
)
from evertome.generation.application.phases.finish.schemas import (
    CROSS_REVIEW,
    FIGURE_REVIEW,
    FINISHER_REPORT,
    PART_REVIEW,
    FinisherReport,
    PartReview,
    Review,
)
from evertome.generation.application.reports import schema_titled
from evertome.generation.application.services import paths_of, services_of
from evertome.generation.domain.evidence import fingerprint
from evertome.generation.domain.models import RoleModels
from evertome.generation.domain.node_notes import noted
from evertome.workflow import NodeContext, NodeResult, Role


def make_review_handler(model: type[BaseModel], kind: str):
    @receives(model)
    def handle(node_context: NodeContext, review: BaseModel) -> NodeResult:
        name, title = review_name(node_context, kind)
        saved = {"title": title.text(), **review.model_dump()}
        write_json_atomic(review_path(paths_of(node_context), name), saved)
        count = len(review.findings)  # type: ignore[attr-defined]
        return NodeResult(
            "done",
            updates={"error_streak": 0},
            attributes={"evertome.review.sha256": fingerprint({"name": name, **saved})},
            **noted("finish_review_done", title=title, count=count),
        )

    handle.__qualname__ = f"handle_finish_review[{kind}]"
    return handle


def part_prompt(node_context: NodeContext) -> str:
    group = node_context.context["group"]
    return prompts.part_review_prompt(
        node_context.context["requirements"],
        design_of(node_context),
        group["title"],
        group["pages"],
        ledger_text(node_context),
    )


def figure_prompt(node_context: NodeContext) -> str:
    group = node_context.context["group"]
    return prompts.figure_review_prompt(design_of(node_context), group["title"], group["figures"])


def cross_prompt(node_context: NodeContext) -> str:
    paths = paths_of(node_context)
    part_reviews = [
        read_json(path) or {} for path in sorted((paths.finish_dir / "reviews").glob("*-text.json"))
    ]
    return prompts.cross_review_prompt(
        node_context.context["requirements"],
        design_of(node_context),
        part_reviews,
        ledger_text(node_context),
    )


def finisher_prompt(node_context: NodeContext) -> str:
    return prompts.finisher_prompt(
        node_context.context["requirements"],
        design_of(node_context),
        node_context.context.get("automatic_findings", []),
        ledger_text(node_context),
        check_command(),
    )


@receives(FinisherReport)
def handle_finisher(node_context: NodeContext, report: FinisherReport) -> NodeResult:
    counts = record_batch(
        paths_of(node_context),
        node_context.context.get("automatic_findings", []),
        report.summary,
        [result.model_dump() for result in report.results],
    )
    return NodeResult(
        "done",
        updates={
            "error_streak": 0,
            "finisher_batch": int(node_context.context.get("finisher_batch", 0)) + 1,
        },
        **noted("finish_fixed", done=counts["done"], not_done=counts["total"] - counts["done"]),
    )


def reviewer_protected(node_context: NodeContext) -> list[Path]:
    """ほかのフェーズの検査役と同じ場所に、仕上げの記録（finish/）を足す。"""
    return [*phase_reviewer_protected(node_context), paths_of(node_context).finish_dir]


def finisher_protected(node_context: NodeContext) -> list[Path]:
    paths = paths_of(node_context)
    progress = services_of(node_context).progress.progress()
    held = (
        [
            paths.draft_path(c.id)
            for c in progress.chapters
            if c.status == "needs_human" and c.review_return
        ]
        if progress
        else []
    )
    return [
        *held,
        paths.finish_dir,
        paths.revise_dir,
        paths.write_dir,
        paths.design_dir,
        paths.requirements_dir,
        paths.assets_dir,
        paths.code_dir,
        paths.meta_path,
    ]


def make_roles(models: RoleModels) -> list[Role]:
    common: dict[str, Any] = ROLE_DEFAULTS
    return [
        Role(
            "part_reviewer",
            READ_TOOLS,
            prompt=part_prompt,
            protected_paths=reviewer_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(PartReview, PART_REVIEW),
            output_handler=make_review_handler(PartReview, "text"),
            model=models["consistency_reviewer"],
            description="部を通して読み、揺れと食い違いを指摘し、部の要約と決めごとを書き出す",
            **common,
        ),
        Role(
            "figure_reviewer",
            READ_TOOLS,
            prompt=figure_prompt,
            protected_paths=reviewer_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(Review, FIGURE_REVIEW),
            output_handler=make_review_handler(Review, "figures"),
            model=models["figure_reviewer"],
            description="部の図を並べて、描き方の揃いと読みやすさを見る",
            **common,
        ),
        Role(
            "cross_reviewer",
            READ_TOOLS,
            prompt=cross_prompt,
            protected_paths=reviewer_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(Review, CROSS_REVIEW),
            output_handler=make_review_handler(Review, "cross"),
            model=models["consistency_reviewer"],
            description="部ごとの要約を並べて、部をまたぐ食い違いを探し、原文で確かめる",
            **common,
        ),
        Role(
            "finisher",
            writer_tools(),
            prompt=finisher_prompt,
            protected_paths=finisher_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(FinisherReport, FINISHER_REPORT),
            output_handler=handle_finisher,
            model=models["finisher"],
            description="レビューの指摘のうち、表記・用語・言い回し・図だけを指摘どおりに直す",
            **common,
        ),
    ]
