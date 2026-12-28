"""計画フェーズの役：計画エージェント（構成・細分化）と計画レビュー。

どの役もファイルを書かない。構造化した出力で返し、受け取る関数が design/ に書く。
書く場所をプログラムが決めるので、役が別のファイルを書き換える心配がない。
"""

from typing import Any

from evertome.common.files import read_json, write_json_atomic
from evertome.generation.application.agents import ROLE_DEFAULTS, output_problem, receives
from evertome.generation.application.phases.plan import prompts, repair
from evertome.generation.application.phases.plan.schemas import MotionCheck, PlanReview
from evertome.generation.application.reports import schema_titled
from evertome.generation.application.services import services_of
from evertome.generation.domain.design import Outline, PartDetail, parts_needing_detail
from evertome.generation.domain.evidence import plan_review_key
from evertome.generation.domain.models import RoleModels
from evertome.generation.domain.motion_checks import MOTION_VERSION, Place, still_points
from evertome.generation.domain.node_notes import noted
from evertome.generation.domain.ports import PlanRepository
from evertome.workflow import NodeContext, NodeResult, Role

RESEARCH_TOOLS = ("WebSearch", "WebFetch")


def store_of(node_context: NodeContext) -> PlanRepository:
    return services_of(node_context).plan


def errors_for(context: dict[str, Any], target: str) -> list[dict[str, Any]]:
    return [error for error in context.get("errors", []) if error.get("target") == target]


def outline_prompt(node_context: NodeContext) -> str:
    context = node_context.context
    previous = repair.view(node_context).outline()
    return repair.scope(node_context) + prompts.outline_prompt(
        context["requirements"],
        previous.model_dump() if previous else None,
        errors_for(context, "outline"),
        context.get("round", 1),
    )


@receives(Outline, keep_rejected=True)
def handle_outline(node_context: NodeContext, outline: Outline) -> NodeResult:
    store = store_of(node_context)
    context = node_context.context
    # 1 周目は要件書が変わっているかもしれないので、すべての部を細分化する。
    # 2 周目からは、中身が変わった部と指摘のあった部だけやり直す（#130）
    previous = store.outline() if context.get("round", 1) > 1 else None
    flagged = {str(error.get("target")) for error in context.get("errors", [])}
    extra: dict[str, Any] = {"outline_round": context["round"]}
    if context.get("candidate"):
        extra["candidate"] = repair.merge_outline(node_context, outline)
        outline = repair.Candidate(extra["candidate"]).outline()
    else:
        store.save_outline(outline)
    parts = [part.id for part in outline.parts]
    todo = [
        part_id
        for part_id in parts
        if part_id in parts_needing_detail(previous, outline, flagged)
        or store.part(part_id) is None
    ]
    if context.get("candidate"):
        todo = [part_id for part_id in parts if part_id in flagged]
    else:
        store.save_remaining(context["requirements_version"], todo)
    chapters = sum(len(part.chapters) for part in outline.parts)
    return NodeResult(
        "done",
        updates={"parts_todo": todo, "error_streak": 0, **extra},
        attributes={"book.parts": len(parts), "book.chapters": chapters},
        **(
            noted("plan_outline", parts=len(parts), chapters=chapters, todo=todo)
            if todo
            else noted("plan_outline_no_detail", parts=len(parts), chapters=chapters)
        ),
    )


def detail_prompt(node_context: NodeContext) -> str:
    context = node_context.context
    store = repair.view(node_context)
    part_id = context["current_part"]
    outline = store.outline()
    assert outline is not None
    previous = store.part(part_id)
    return repair.scope(node_context) + prompts.detail_prompt(
        context["requirements"],
        outline.model_dump(),
        part_id,
        previous.model_dump() if previous else None,
        errors_for(context, part_id),
    )


@receives(PartDetail, keep_rejected=True)
def handle_detail(node_context: NodeContext, detail: PartDetail) -> NodeResult:
    # 部の ID は役に任せず、いま細分化している部にそろえる
    detail = detail.model_copy(update={"part_id": node_context.context["current_part"]})
    for chapter in detail.chapters:
        chapter.quality_version = MOTION_VERSION
        if chapter.listings is None:
            chapter.listings = []
    ctx = node_context.context
    extra: dict[str, Any] = {
        "detail_runs": {**ctx.get("detail_runs", {}), detail.part_id: ctx["round"]}
    }
    if ctx.get("candidate"):
        extra["candidate"] = repair.merge_detail(node_context, detail)
    else:
        store = store_of(node_context)
        store.save_part(detail)
        version = ctx["requirements_version"]
        left = store.remaining(version) or []
        store.save_remaining(version, [part for part in left if part != detail.part_id])
    sections = sum(len(chapter.sections) for chapter in detail.chapters)
    return NodeResult(
        "done",
        updates={"error_streak": 0, **extra},
        **noted(
            "plan_detail", part=detail.part_id, chapters=len(detail.chapters), sections=sections
        ),
    )


def review_prompt(node_context: NodeContext) -> str:
    context = node_context.context
    store = repair.view(node_context)
    outline = store.outline()
    assert outline is not None
    return repair.scope(node_context) + prompts.review_prompt(
        context["requirements"],
        outline.model_dump(),
        [detail.model_dump() for detail in store.details()],
        context.get("review_errors", []),
        context.get("review_attempts", 0) + 1,
        list(still_points(store.details())),
        context.get("declared", []),
    )


def motion_errors(checks: list[MotionCheck], still: dict[Place, str]) -> list[dict[str, Any]]:
    """動かさないと分からない説明を、担当の部に戻す。"""
    return [
        dict(
            target=still[check.place],
            location=f"{check.chapter_id} {check.section_id} #{check.index}",
            problem=f"動かさないと分からない説明に動く教材がない：{check.follow}（{check.reason}）",
            fix="motion を決め直し、stage で一手ずつか、値を変えて確かめられるようにする",
        )
        for check in checks
        if check.place in still and not check.clear_without_motion
    ]


@receives(PlanReview)
def handle_review(node_context: NodeContext, review: PlanReview) -> NodeResult:
    round_number = node_context.context.get("round", 1)
    still = still_points(repair.view(node_context).details())
    unjudged = [
        f"{chapter} {section} #{index}"
        for chapter, section, index in still.keys()
        - {check.place for check in review.motion_checks}
    ]
    asked = (node_context.context.get("output_failure") or {}).get("node") == node_context.node_id
    if unjudged and not asked:
        return output_problem(
            node_context, "motion_checks に判定がない説明：" + "、".join(sorted(unjudged))
        )
    if unjudged:  # 聞き直しても抜けたら、本づくりは止めずに抜けたことを残す
        review.improvements.append(
            "動かさずに分かるかの判定がないまま進めた説明：" + "、".join(sorted(unjudged))
        )
    errors = [error.model_dump() for error in review.errors]
    errors += motion_errors(review.motion_checks, still)
    errors, outside = repair.split_errors(node_context, errors)
    if outside:
        kept = {(error["location"], error["problem"]) for error in errors}
        review.errors = [e for e in review.errors if (e.location, e.problem) in kept]
        review.improvements += [
            f"再計画の対象外の章：{e['location']}：{e['problem']}（{e['fix']}）" for e in outside
        ]
    if not node_context.context.get("candidate"):
        store_of(node_context).save_review(round_number, review.model_dump())
    else:
        write_json_atomic(
            node_context.run_dir / f"repair-review-{round_number}.json", review.model_dump()
        )
    checked = read_json(node_context.run_dir / f"quality-plan-{round_number}.json", {})
    for error in errors:
        if "全体規約" in error["problem"] or "conventions" in error["location"]:
            error["target"] = "outline"
    return NodeResult(
        "failed" if errors else "passed",
        updates={
            "errors": errors,
            "review_errors": errors,
            "review_snapshot": dict(checked.get("parts", {}), outline=checked.get("outline")),
            "error_streak": 0,
            "last_check": "review",
            "review_attempts": node_context.context.get("review_attempts", 0) + 1,
        },
        attributes={
            "book.review.errors": len(errors),
            "evertome.review.sha256": plan_review_key(
                read_json(node_context.run_dir / f"quality-plan-{round_number}.json", {})
            ),
        },
        note=review.summary,
    )


def make_roles(models: RoleModels) -> list[Role]:
    common: dict[str, Any] = {
        **ROLE_DEFAULTS,
        "allowed_tools": RESEARCH_TOOLS,
        "max_turns": 80,
        "max_budget_usd": 20.0,
    }
    return [
        Role(
            "planner_outline",
            prompt=outline_prompt,
            output_schema=schema_titled(Outline),
            output_handler=handle_outline,
            model=models["planner"],
            description="要件書から本の構成（部・章・用語）を決める",
            **common,
        ),
        Role(
            "planner_detail",
            prompt=detail_prompt,
            output_schema=schema_titled(PartDetail),
            output_handler=handle_detail,
            model=models["planner"],
            description="部ごとに、章を節・図・コード・合格の条件に細分化する",
            **common,
        ),
        Role(
            "plan_reviewer",
            prompt=review_prompt,
            output_schema=schema_titled(PlanReview),
            output_handler=handle_review,
            model=models["plan_reviewer"],
            description="計画を別の目で検査する（誤りと改善を分けて返す）",
            **common,
        ),
    ]
