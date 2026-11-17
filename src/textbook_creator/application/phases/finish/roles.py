"""仕上げの役：一貫性レビュー（部ごと・全体）、図のレビュー、仕上げエージェント。

レビュー役は読む道具だけを持ち、指摘を構造化した出力で返す。受け取る関数が finish/reviews/ に書く。
仕上げエージェントは原稿と図だけを書き、指摘ごとの結果を返す。
"""

from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from textbook_creator.application.agents import (
    READ_TOOLS,
    check_command,
    screen_edits,
    writer_tools,
)
from textbook_creator.application.models import MODELS
from textbook_creator.application.phases.finish import prompts
from textbook_creator.application.phases.finish.nodes import (
    paths_of,
    record_batch,
    review_name,
    review_path,
)
from textbook_creator.application.phases.finish.schemas import (
    CROSS_REVIEW,
    FIGURE_REVIEW,
    FINISHER_REPORT,
    PART_REVIEW,
    FinisherReport,
    PartReview,
    Review,
)
from textbook_creator.application.reports import schema_titled
from textbook_creator.application.services import services_of
from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.domain.ledger import render_ledger
from textbook_creator.workflow import NodeContext, NodeResult, Role


def design_of(node_context: NodeContext) -> dict[str, Any]:
    design = services_of(node_context).plan.latest_design()
    assert design is not None, "設計書がない"
    return {**design, "version_name": node_context.context.get("design_version", "")}


def ledger_text(node_context: NodeContext) -> str:
    return render_ledger(services_of(node_context).ledger.entries())


def invalid_output(error: ValidationError) -> NodeResult:
    return NodeResult("error", note=f"出力の形が違う：{error.errors()[0].get('msg', '')}")


def make_review_handler(model: type[BaseModel], kind: str):
    def handle(node_context: NodeContext, output: Any) -> NodeResult:
        try:
            review = model.model_validate(output)
        except ValidationError as error:
            return invalid_output(error)
        name, title = review_name(node_context, kind)
        write_json_atomic(
            review_path(paths_of(node_context), name), {"title": title, **review.model_dump()}
        )
        return NodeResult(
            "done",
            updates={"error_streak": 0},
            note=f"{title}：指摘 {len(review.findings)} 件",  # type: ignore[attr-defined]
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


def handle_finisher(node_context: NodeContext, output: Any) -> NodeResult:
    try:
        report = FinisherReport.model_validate(output)
    except ValidationError as error:
        return invalid_output(error)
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
        note=(
            f"直した指摘 {counts['done']} 件、"
            f"直さなかった指摘 {counts['total'] - counts['done']} 件"
        ),
    )


def reviewer_protected(node_context: NodeContext) -> list[Path]:
    paths = paths_of(node_context)
    return [
        paths.manuscript_dir,
        paths.figures_dir,
        paths.code_dir,
        paths.assets_dir,
        paths.finish_dir,
        paths.revise_dir,
        paths.write_dir,
        paths.design_dir,
        paths.requirements_dir,
    ]


def finisher_protected(node_context: NodeContext) -> list[Path]:
    paths = paths_of(node_context)
    return [
        paths.finish_dir,
        paths.revise_dir,
        paths.write_dir,
        paths.design_dir,
        paths.requirements_dir,
        paths.assets_dir,
        paths.code_dir,
        paths.meta_path,
    ]


def make_roles() -> list[Role]:
    common: dict[str, Any] = {"setting_sources": (), "max_turns": 500, "max_budget_usd": 60.0}
    return [
        Role(
            "part_reviewer",
            READ_TOOLS,
            prompt=part_prompt,
            protected_paths=reviewer_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(PartReview, PART_REVIEW),
            output_handler=make_review_handler(PartReview, "text"),
            model=MODELS["consistency_reviewer"],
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
            model=MODELS["figure_reviewer"],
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
            model=MODELS["consistency_reviewer"],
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
            model=MODELS["finisher"],
            description="レビューの指摘のうち、表記・用語・言い回し・図だけを指摘どおりに直す",
            **common,
        ),
    ]
