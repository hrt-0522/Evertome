"""計画フェーズの役：計画エージェント（構成・細分化）と計画レビュー。

どの役もファイルを書かない。構造化した出力で返し、受け取る関数が design/ に書く。
書く場所をプログラムが決めるので、役が別のファイルを書き換える心配がない。
"""

from typing import Any

from pydantic import ValidationError

from textbook_creator.application.models import MODELS
from textbook_creator.application.phases.plan import prompts
from textbook_creator.application.phases.plan.schemas import PlanReview, schema_of
from textbook_creator.application.services import services_of
from textbook_creator.domain.design import Outline, PartDetail, parts_needing_detail
from textbook_creator.domain.ports import PlanRepository
from textbook_creator.workflow import NodeContext, NodeResult, Role

RESEARCH_TOOLS = ("WebSearch", "WebFetch")


def store_of(node_context: NodeContext) -> PlanRepository:
    return services_of(node_context).plan


def errors_for(context: dict[str, Any], target: str) -> list[dict[str, Any]]:
    return [error for error in context.get("errors", []) if error.get("target") == target]


def invalid_output(error: ValidationError) -> NodeResult:
    return NodeResult("error", note=f"出力の形が違う：{error.errors()[0].get('msg', '')}")


def outline_prompt(node_context: NodeContext) -> str:
    context = node_context.context
    previous = store_of(node_context).outline()
    return prompts.outline_prompt(
        context["requirements"],
        previous.model_dump() if previous else None,
        errors_for(context, "outline"),
        context.get("round", 1),
    )


def handle_outline(node_context: NodeContext, output: Any) -> NodeResult:
    try:
        outline = Outline.model_validate(output)
    except ValidationError as error:
        return invalid_output(error)
    store = store_of(node_context)
    context = node_context.context
    # 1 周目は要件書が変わっているかもしれないので、すべての部を細分化する。
    # 2 周目からは、中身が変わった部と指摘のあった部だけやり直す（#130）
    previous = store.outline() if context.get("round", 1) > 1 else None
    flagged = {str(error.get("target")) for error in context.get("errors", [])}
    store.save_outline(outline)
    parts = [part.id for part in outline.parts]
    todo = [
        part_id
        for part_id in parts
        if part_id in parts_needing_detail(previous, outline, flagged)
        or store.part(part_id) is None
    ]
    chapters = sum(len(part.chapters) for part in outline.parts)
    return NodeResult(
        "done",
        updates={"parts_todo": todo, "error_streak": 0},
        attributes={"book.parts": len(parts), "book.chapters": chapters},
        note=f"構成：{len(parts)} 部 {chapters} 章（細分化する部：{'、'.join(todo) or 'なし'}）",
    )


def detail_prompt(node_context: NodeContext) -> str:
    context = node_context.context
    store = store_of(node_context)
    part_id = context["current_part"]
    outline = store.outline()
    assert outline is not None
    previous = store.part(part_id)
    return prompts.detail_prompt(
        context["requirements"],
        outline.model_dump(),
        part_id,
        previous.model_dump() if previous else None,
        errors_for(context, part_id),
    )


def handle_detail(node_context: NodeContext, output: Any) -> NodeResult:
    try:
        detail = PartDetail.model_validate(output)
    except ValidationError as error:
        return invalid_output(error)
    # 部の ID は役に任せず、いま細分化している部にそろえる
    detail = detail.model_copy(update={"part_id": node_context.context["current_part"]})
    store_of(node_context).save_part(detail)
    sections = sum(len(chapter.sections) for chapter in detail.chapters)
    return NodeResult(
        "done",
        updates={"error_streak": 0},
        note=f"{detail.part_id}：{len(detail.chapters)} 章 {sections} 節",
    )


def review_prompt(node_context: NodeContext) -> str:
    context = node_context.context
    store = store_of(node_context)
    outline = store.outline()
    assert outline is not None
    return prompts.review_prompt(
        context["requirements"],
        outline.model_dump(),
        [detail.model_dump() for detail in store.details()],
        context.get("review_errors", []),
        context.get("round", 1),
    )


def handle_review(node_context: NodeContext, output: Any) -> NodeResult:
    try:
        review = PlanReview.model_validate(output)
    except ValidationError as error:
        return invalid_output(error)
    round_number = node_context.context.get("round", 1)
    store_of(node_context).save_review(round_number, review.model_dump())
    errors = [error.model_dump() for error in review.errors]
    return NodeResult(
        "passed" if review.passed else "failed",
        updates={"errors": errors, "review_errors": errors, "error_streak": 0},
        attributes={"book.review.errors": len(errors)},
        note=review.summary,
    )


def make_roles() -> list[Role]:
    common: dict[str, Any] = {
        "allowed_tools": RESEARCH_TOOLS,
        # 個人の設定も本のフォルダの設定も読まない（要るものはすべてプロンプトで渡す）
        "setting_sources": (),
        "max_turns": 80,
        "max_budget_usd": 20.0,
    }
    return [
        Role(
            "planner_outline",
            prompt=outline_prompt,
            output_schema=schema_of(Outline),
            output_handler=handle_outline,
            model=MODELS["planner"],
            description="要件書から本の構成（部・章・用語）を決める",
            **common,
        ),
        Role(
            "planner_detail",
            prompt=detail_prompt,
            output_schema=schema_of(PartDetail),
            output_handler=handle_detail,
            model=MODELS["planner"],
            description="部ごとに、章を節・図・コード・合格の条件に細分化する",
            **common,
        ),
        Role(
            "plan_reviewer",
            prompt=review_prompt,
            output_schema=schema_of(PlanReview),
            output_handler=handle_review,
            model=MODELS["plan_reviewer"],
            description="計画を別の目で検査する（誤りと改善を分けて返す）",
            **common,
        ),
    ]
