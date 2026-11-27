"""計画フェーズの関数ノード（決まった手順。エージェントは使わない）。"""

from typing import Any

from textbook_creator.application.services import BookServices, services_of
from textbook_creator.application.versioning import design_message, record_version
from textbook_creator.domain.design import check_outline, check_part
from textbook_creator.domain.ports import PlanRepository
from textbook_creator.workflow import NodeContext, NodeResult, Registry

MAX_ROUNDS = 4  # 計画レビューの周の上限。超えたら、残った指摘を記録して確定する


MAX_ERROR_STREAK = 3  # セッションのエラーが続いたときに試し直す回数


def store_of(node_context: NodeContext) -> PlanRepository:
    return services_of(node_context).plan


def load_requirements(node_context: NodeContext) -> NodeResult:
    store = services_of(node_context).intake
    versions = store.versions()
    if not versions:
        return NodeResult("missing", note="要件書がまだ確定していない")
    version = versions[-1]
    requirements = store.latest() or {}
    return NodeResult(
        "ready",
        updates={
            "requirements": requirements,
            "requirements_version": version.number,
            "round": 1,
            "errors": [],
            "review_errors": [],
            "error_streak": 0,
        },
        attributes={"textbook_creator.book.requirements.version": version.number},
        note=f"要件書 v{version.number:03d}：{requirements.get('title', '')}",
    )


def pick_part(node_context: NodeContext) -> NodeResult:
    todo = list(node_context.context.get("parts_todo", []))
    if not todo:
        return NodeResult("none_left")
    return NodeResult(
        "found",
        updates={"current_part": todo[0], "parts_todo": todo[1:]},
        note=f"{todo[0]} を細分化する",
    )


def machine_errors(store: PlanRepository) -> list[dict[str, Any]]:
    outline = store.outline()
    if outline is None:
        return [
            {"target": "outline", "location": "全体", "problem": "構成がない", "fix": "構成を作る"}
        ]
    errors = [
        {"target": "outline", "location": "構成", "problem": problem, "fix": "決まりに合わせて直す"}
        for problem in check_outline(outline)
    ]
    for part in outline.parts:
        detail = store.part(part.id)
        if detail is None:
            errors.append(
                {
                    "target": part.id,
                    "location": part.id,
                    "problem": "細分化がない",
                    "fix": "この部を細分化する",
                }
            )
            continue
        errors += [
            {
                "target": part.id,
                "location": part.id,
                "problem": problem,
                "fix": "構成に合わせて直す",
            }
            for problem in check_part(outline, detail)
        ]
    return errors


def validate_design(node_context: NodeContext) -> NodeResult:
    errors = machine_errors(store_of(node_context))
    if errors:
        return NodeResult(
            "invalid",
            updates={"errors": errors},
            attributes={"book.check.errors": len(errors)},
            note=f"機械の検査で {len(errors)} 件",
        )
    return NodeResult("valid", note="機械の検査は通った")


def route(node_context: NodeContext) -> NodeResult:
    """指摘の行き先を決める。構成の誤りなら構成から、部の誤りならその部だけやり直す。"""
    context = node_context.context
    errors = context.get("errors", [])
    if not errors:
        return NodeResult("passed")
    round_number = context.get("round", 1)
    if round_number >= MAX_ROUNDS:
        return NodeResult("exhausted", note=f"{MAX_ROUNDS} 周で直りきらなかった。記録して進める")
    outline = store_of(node_context).outline()
    part_ids = [part.id for part in outline.parts] if outline else []
    targets = {error.get("target") for error in errors}
    updates: dict[str, Any] = {"round": round_number + 1}
    if "outline" in targets or not targets & set(part_ids):
        return NodeResult(
            "revise_outline", updates=updates, note=f"{round_number + 1} 周目：構成から直す"
        )
    updates["parts_todo"] = [part_id for part_id in part_ids if part_id in targets]
    return NodeResult(
        "revise_parts",
        updates=updates,
        note=f"{round_number + 1} 周目：{'、'.join(updates['parts_todo'])} を直す",
    )


def freeze_design(node_context: NodeContext) -> NodeResult:
    context = node_context.context
    path = store_of(node_context).freeze(
        context.get("requirements_version", 0), context.get("errors", [])
    )
    record_version(services_of(node_context), design_message(path.stem))
    return NodeResult(
        "frozen",
        updates={"design_version": path.stem},
        note=f"設計書 {path.stem} を確定した",
    )


def error_streak(node_context: NodeContext) -> NodeResult:
    """セッションのエラーを数える。続けば、この計画の実行を失敗にする。"""
    streak = node_context.context.get("error_streak", 0) + 1
    if streak > MAX_ERROR_STREAK:
        return NodeResult("give_up", note=f"エラーが {MAX_ERROR_STREAK} 回続いた")
    return NodeResult(
        "retry", updates={"error_streak": streak}, note=f"エラー（{streak} 回目）。試し直す"
    )


def domain_view(services: BookServices) -> dict[str, Any]:
    store = services.plan
    outline = store.outline()
    rows = []
    if outline:
        for part in outline.parts:
            detail = store.part(part.id)
            details = {chapter.chapter_id: chapter for chapter in detail.chapters} if detail else {}
            for chapter in part.chapters:
                planned = details.get(chapter.id)
                rows.append(
                    [
                        part.id,
                        chapter.id,
                        chapter.title,
                        len(planned.sections) if planned else "—",
                        len(planned.acceptance) if planned else "—",
                    ]
                )
    versions = [path.stem for path in services.paths.design_versions()]
    return {
        "title": f"設計書（確定：{versions[-1] if versions else 'まだ'}）",
        "columns": ["部", "章", "題", "節", "合格の条件"],
        "rows": rows,
    }


def register(registry: Registry) -> None:
    for function in (load_requirements, pick_part, validate_design, route, freeze_design):
        registry.function()(function)
    for name in ("outline", "detail", "review"):
        registry.function(f"{name}_error")(error_streak)
