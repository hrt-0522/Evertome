"""直すループの役：直す役、内容の検査役、出典の検査役。

実行フェーズの役と同じ取り決め：直す役は原稿・図・コードだけを書き、報告を構造化した出力で返す。
2 つの検査役は書く道具を持たず、判定を構造化した出力で返す。受け取る関数が revise/rounds/ に書く。
"""

from pathlib import Path
from typing import Any

from pydantic import ValidationError

from textbook_creator.book.models import MODELS
from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.revise import prompts
from textbook_creator.book.revise.nodes import item_of, paths_of, rounds_of
from textbook_creator.book.revise.schemas import (
    FIXER_REPORT,
    REVISION_CITATION_REVIEW,
    REVISION_CONTENT_REVIEW,
    RevisionReview,
)
from textbook_creator.book.write.ledger import Ledger, render_ledger
from textbook_creator.book.write.roles import (
    READ_TOOLS,
    ROUNDS_PER_ATTEMPT,
    WEB_TOOLS,
    check_command,
    writer_tools,
)
from textbook_creator.book.write.schemas import WriterReport, schema_titled
from textbook_creator.engine import NodeContext, NodeResult, Role


def design_of(node_context: NodeContext) -> dict[str, Any]:
    design = PlanStore(paths_of(node_context)).latest_design()
    assert design is not None, "設計書がない"
    return {**design, "version_name": node_context.context.get("design_version", "")}


def position(node_context: NodeContext) -> tuple[str, int, int]:
    context = node_context.context
    return context["revision_id"], int(context["attempt"]), int(context["round"])


def invalid_output(error: ValidationError) -> NodeResult:
    return NodeResult("error", note=f"出力の形が違う：{error.errors()[0].get('msg', '')}")


def diff_path_of(node_context: NodeContext) -> str:
    item_id, attempt, round_number = position(node_context)
    path = rounds_of(node_context).round_dir(item_id, attempt, round_number) / "changes.diff"
    return path.relative_to(node_context.project_root).as_posix()


# --- 直す役 ---


def previous_results(node_context: NodeContext) -> dict[str, Any]:
    item_id, attempt, round_number = position(node_context)
    rounds = rounds_of(node_context)
    if round_number > 1:
        return {
            "content": rounds.round_file(item_id, attempt, round_number - 1, "content"),
            "citations": rounds.round_file(item_id, attempt, round_number - 1, "citations"),
            "gate_problems": node_context.context.get("gate_problems", []),
        }
    if attempt > 1:
        item = item_of(node_context)
        return {"note": item.history[-2].note if len(item.history) > 1 else ""}
    return {}


def fixer_prompt(node_context: NodeContext) -> str:
    _, _, round_number = position(node_context)
    return prompts.fixer_prompt(
        node_context.context["requirements"],
        design_of(node_context),
        item_of(node_context),
        render_ledger(Ledger(paths_of(node_context)).entries()),
        round_number,
        ROUNDS_PER_ATTEMPT,
        previous_results(node_context),
        check_command(),
    )


def handle_fixer(node_context: NodeContext, output: Any) -> NodeResult:
    try:
        report = WriterReport.model_validate(output)
    except ValidationError as error:
        return invalid_output(error)
    item_id, attempt, round_number = position(node_context)
    rounds_of(node_context).save_round_file(
        item_id, attempt, round_number, "fixer", report.model_dump()
    )
    return NodeResult("done", updates={"error_streak": 0}, note=report.summary[:300])


def fixer_protected(node_context: NodeContext) -> list[Path]:
    paths = paths_of(node_context)
    return [
        paths.revise_dir,
        paths.write_dir,
        paths.design_dir,
        paths.requirements_dir,
        paths.assets_dir,
        paths.meta_path,
    ]


# --- 2 つの検査 ---


def previous_review(node_context: NodeContext, name: str) -> dict[str, Any] | None:
    item_id, attempt, round_number = position(node_context)
    if round_number <= 1:
        return None
    return rounds_of(node_context).round_file(item_id, attempt, round_number - 1, name)


def fixer_report(node_context: NodeContext) -> dict[str, Any] | None:
    item_id, attempt, round_number = position(node_context)
    return rounds_of(node_context).round_file(item_id, attempt, round_number, "fixer")


def content_prompt(node_context: NodeContext) -> str:
    return prompts.content_review_prompt(
        node_context.context["requirements"],
        design_of(node_context),
        item_of(node_context),
        render_ledger(Ledger(paths_of(node_context)).entries()),
        diff_path_of(node_context),
        fixer_report(node_context),
        previous_review(node_context, "content"),
    )


def citation_prompt(node_context: NodeContext) -> str:
    return prompts.citation_review_prompt(
        node_context.context["requirements"],
        design_of(node_context),
        item_of(node_context),
        diff_path_of(node_context),
        fixer_report(node_context),
        previous_review(node_context, "citations"),
    )


def make_review_handler(name: str, label: str):
    def handle(node_context: NodeContext, output: Any) -> NodeResult:
        try:
            review = RevisionReview.model_validate(output)
        except ValidationError as error:
            return invalid_output(error)
        item_id, attempt, round_number = position(node_context)
        rounds_of(node_context).save_round_file(
            item_id,
            attempt,
            round_number,
            name,
            {**review.model_dump(), "passed": review.passed},
        )
        return NodeResult(
            "done",
            updates={"error_streak": 0},
            attributes={f"book.revise.{name}.passed": review.passed},
            note=(
                f"{label}：{'合格' if review.passed else '不合格'}"
                f"（修正項目 {'直った' if review.item_resolved else 'まだ'}、"
                f"誤り {len(review.errors)} 件）"
            ),
        )

    handle.__qualname__ = f"handle_revision_review[{name}]"
    return handle


def reviewer_protected(node_context: NodeContext) -> list[Path]:
    paths = paths_of(node_context)
    return [
        paths.manuscript_dir,
        paths.figures_dir,
        paths.code_dir,
        paths.assets_dir,
        paths.revise_dir,
        paths.write_dir,
        paths.design_dir,
        paths.requirements_dir,
    ]


def make_roles() -> list[Role]:
    common: dict[str, Any] = {"setting_sources": (), "max_turns": 500, "max_budget_usd": 60.0}
    return [
        Role(
            "fixer",
            writer_tools(),
            prompt=fixer_prompt,
            protected_paths=fixer_protected,
            output_schema=schema_titled(WriterReport, FIXER_REPORT),
            output_handler=handle_fixer,
            model=MODELS["writer"],
            description="採用した修正項目 1 件を、直すページの範囲で最小限に直す",
            **common,
        ),
        Role(
            "revision_content_reviewer",
            READ_TOOLS,
            prompt=content_prompt,
            protected_paths=reviewer_protected,
            output_schema=schema_titled(RevisionReview, REVISION_CONTENT_REVIEW),
            output_handler=make_review_handler("content", "内容の検査"),
            model=MODELS["content_reviewer"],
            description="修正項目が直ったかと、直しが新しい誤りを入れていないかを検査する",
            **common,
        ),
        Role(
            "revision_citation_reviewer",
            (*READ_TOOLS, *WEB_TOOLS),
            prompt=citation_prompt,
            protected_paths=reviewer_protected,
            output_schema=schema_titled(RevisionReview, REVISION_CITATION_REVIEW),
            output_handler=make_review_handler("citations", "出典の検査"),
            model=MODELS["citation_reviewer"],
            description="直しで変わった出典が、本文の主張を支えているかを確かめる",
            **common,
        ),
    ]
