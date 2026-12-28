"""計画フェーズの関数ノード（決まった手順。エージェントは使わない）。"""

from typing import Any

from evertome.common.files import write_json_atomic
from evertome.generation.application import review_returns as returns
from evertome.generation.application.phases.plan import repair
from evertome.generation.application.retries import error_streak
from evertome.generation.application.services import BookServices, services_of
from evertome.generation.application.site.stage_trial import trial_errors
from evertome.generation.application.versioning import design_message, record_version
from evertome.generation.domain.design import (
    STAGE_PROBLEM,
    Explanation,
    check_outline,
    check_part,
    fulfilled,
    practice_issues,
    use_static_alternatives,
)
from evertome.generation.domain.evidence import fingerprint
from evertome.generation.domain.line_contract import GUIDE, display_conflict
from evertome.generation.domain.motion_checks import motion_issues
from evertome.generation.domain.node_notes import noted
from evertome.generation.domain.ports import PlanRepository
from evertome.generation.domain.series import normalized, unmet
from evertome.workflow import NodeContext, NodeResult, Registry

MAX_ROUNDS = 4  # 機械検査の不合格と内容査読に別々に適用。超えたら、残った指摘を記録して確定する


PRACTICE_FIX = (
    "読者と到達目標に戻り、説明の位置・試す条件・観察・理由をそろえる。"
    "未対応なら実例の比較か紙上演習を使う"
)
STAGE_FIX = "stage の source・controls・legend・answers のうち、指摘の所を直す。動く図はやめない"


def store_of(node_context: NodeContext) -> PlanRepository:
    return services_of(node_context).plan


def design_feedback(services: BookServices, version: int) -> list[dict[str, Any]]:
    """同じ要件で計画し直すとき、直近の設計の担当部にだけ指摘を戻す。"""
    design = services.plan.latest_design()
    if not design or design.get("requirements_version") != version:
        return []
    errors = [
        issue
        for issue in design.get("unresolved", [])
        if "【設計】" in issue["problem"] and issue.get("status") != "unchecked"
    ]
    progress = services.progress.progress()
    if not progress or progress.design_version != f"v{design['version']:03d}":
        return errors
    owners = {
        c["chapter_id"]: part["part_id"] for part in design["parts"] for c in part["chapters"]
    }
    for chapter in progress.chapters:
        if chapter.status != "needs_human" or chapter.id not in owners:
            continue
        ticket = chapter.review_return
        if ticket and not returns.unchanged(services, chapter, design):
            continue
        issues = (
            ticket.get("issues")
            if ticket
            else [
                issue
                for name in ("content", "citations")
                for issue in returns.findings(
                    services.chapter_rounds.latest_round_file(chapter.id, name) or {}, name
                )
            ]
        )
        errors.extend(returns.planning_errors(design, {chapter.id: {"issues": issues}}))
    for item in services.revisions.items():
        if item.status != "needs_human":
            continue
        for chapter in item.pages:
            if chapter not in owners:
                continue
            rounds = (
                services.chapter_rounds
                if item.kind == "rewrite"
                else services.revision_rounds(item.pages)
            )
            issues = [
                issue
                for name in ("content", "citations")
                for issue in returns.findings(
                    rounds.latest_round_file(chapter if item.kind == "rewrite" else item.id, name)
                    or {},
                    name,
                )
            ]
            errors.extend(returns.planning_errors(design, {chapter: {"issues": issues}}))
    return errors


def load_requirements(node_context: NodeContext) -> NodeResult:
    store = services_of(node_context).intake
    versions = store.versions()
    if not versions:
        return NodeResult("missing", **noted("plan_no_requirements"))
    version = versions[-1]
    requirements = store.latest() or {}
    services = services_of(node_context)
    design = services.plan.latest_design() or {}
    tickets = returns.pending(services, design)
    extra = {}
    outcome = "ready"
    if tickets:
        errors = returns.planning_errors(design, tickets)
        targets = {e["target"] for e in errors}
        parts = [p["part_id"] for p in design["parts"] if p["part_id"] in targets]
        extra = dict(
            tickets=tickets,
            parent=fingerprint(design),
            candidate=design,
            parts_todo=parts,
            errors=errors,
            review_errors=errors,
        )
        if "outline" not in targets:
            outcome = "parts"
    elif (left := services.plan.remaining(version.number)) is not None:
        # 確定の前に失敗で終わった計画は、できた構成と部を残して続ける
        extra = {"parts_todo": left}
        outcome = "parts"
    return NodeResult(
        outcome,
        updates={
            "requirements": requirements,
            "requirements_version": version.number,
            "round": 1,
            "machine_failures": 0,
            "review_attempts": 0,
            "errors": design_feedback(services_of(node_context), version.number),
            "review_errors": [],
            "declared": [],
            "declared_asked": False,
            **extra,
            "error_streak": 0,
        },
        attributes={"evertome.book.requirements.version": version.number},
        **noted(
            "plan_requirements",
            version=f"v{version.number:03d}",
            title=requirements.get("title", ""),
        ),
    )


def pick_part(node_context: NodeContext) -> NodeResult:
    todo = list(node_context.context.get("parts_todo", []))
    if not todo:
        return NodeResult("none_left")
    return NodeResult(
        "found",
        updates={"current_part": todo[0], "parts_todo": todo[1:]},
        **noted("plan_detail_part", part=todo[0]),
    )


def machine_errors(store: PlanRepository | repair.Candidate, style: str) -> list[dict[str, Any]]:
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
        for plan in detail.chapters:
            assigned = next((c.interactions for c in part.chapters if c.id == plan.chapter_id), [])
            for need in assigned:
                if need.mode != "unsupported" and not fulfilled(plan, need):
                    errors.append(
                        dict(
                            target=part.id,
                            location=plan.chapter_id,
                            problem=f"要件未達：{need.mode} {need.metrics} に対応する説明がない",
                            fix=(
                                f"同じ説明で図の位置 figure_position={need.figure_position}、"
                                f"構造 layout={need.layout}、"
                                f"解答順 answer_order={need.answer_order}、"
                                f"入力単位 unit={need.unit} を満たす。None は指定なし。"
                                "実現不能なら代替と unmet を残す"
                            ),
                        )
                    )
            listings = plan.listings or []
            issues = [f"{spec.file} {issue}" for spec in listings for issue in spec.problems()]
            if len({spec.file for spec in listings}) != len(listings):
                issues.append("掲載コードのファイル名が重複")
            if len(listings) < len(plan.code):
                issues.append("計画したコードに対応する listings がない")
            for issue in issues:
                errors.append(
                    dict(
                        target=part.id,
                        location=plan.chapter_id,
                        problem=issue,
                        fix="全例の file・stdout・figures をそろえ、未対応は検証済み出力にする",
                    )
                )
        errors += [
            dict(
                target=part.id,
                location=f"{chapter_id} {section_id} #{index}",
                problem=reason,
                fix="change（読者が追う変化）から考え直し、way と kinds をそろえる",
            )
            for (chapter_id, section_id, index), reason in motion_issues(detail)
        ]
        for chapter, section, i, reason in practice_issues(detail, style):
            point = section.points[i]
            errors.append(
                dict(
                    target=part.id,
                    location=f"{chapter} {section.id} #{i + 1}",
                    problem=(
                        "要件未達：数列 " + reason
                        if isinstance(point, Explanation)
                        and point.practice
                        and point.practice.mode == "series"
                        else reason
                    ),
                    fix=STAGE_FIX if reason.startswith(STAGE_PROBLEM) else PRACTICE_FIX,
                )
            )
    return errors


def declared_gaps(store: PlanRepository | repair.Candidate) -> list[dict[str, Any]]:
    """今の部品では実現できないと、計画役が記録した約束。選んだ役に返す。"""
    outline = store.outline()
    gaps = [
        dict(
            target="outline",
            location=chapter.id,
            problem=f"要件未達：対応する操作がない：{need.requirement}",
            fix="動く図 stage、掲載コード code などの操作で果たせないか見直す。できなければ残す",
        )
        for part in (outline.parts if outline else [])
        for chapter in part.chapters
        for need in chapter.interactions
        if need.mode == "unsupported"
    ]
    return gaps + [
        dict(
            target=part.part_id,
            location=chapter.chapter_id,
            problem="要件未達：" + gap,
            fix="実現可能な手段を再検討する。できなければ、代替と未達の記録を残す",
        )
        for part in store.details()
        for chapter in part.chapters
        for gap in chapter.unmet
    ]


def display_errors(
    requirements: dict[str, Any], conventions: list[str], active: bool
) -> list[dict[str, Any]]:
    """自動で決めた規約は構成へ。要件そのものは書き換えない。"""
    fields = ("goals", "in_scope", "constraints", "format", "theme", "done_definition", "style")
    sources = [("明示要件 " + k, str(requirements.get(k, ""))) for k in fields]
    sources.extend((f"conventions[{i}]", rule) for i, rule in enumerate(conventions))
    return [
        dict(
            target="outline",
            location=location,
            problem=f"【設計】【全体】要件未達：{location} と数直線の凡例・小数表示が矛盾",
            fix="自動の conventions は構成で直す。明示要件は維持し、変更不能なら未達。" + GUIDE,
        )
        for location, text in sources
        if (active or "数直線" in text) and display_conflict(text)
    ]


def validate_design(node_context: NodeContext) -> NodeResult:
    store = repair.view(node_context)
    errors = machine_errors(store, node_context.context["requirements"].get("style", ""))
    details = list(store.details())
    practices = []
    seen = set()
    for part in details:
        for chapter in part.chapters:
            for section in chapter.sections:
                for point in section.points:
                    if isinstance(point, Explanation) and (p := point.practice):
                        practices.append(p)
                        if p.mode == "series":
                            signature = tuple(
                                sorted(
                                    (normalized(t.question), normalized(t.why)) for t in p.trials
                                )
                            )
                            if signature in seen:
                                errors.append(
                                    dict(
                                        target=part.part_id,
                                        location=section.id,
                                        problem="要件未達：数値だけを替えた重複",
                                        fix="別の観測や判断に移す",
                                    )
                                )
                            seen.add(signature)
    ctx = node_context.context
    outline = store.outline()
    if outline:
        active = any(p.series or p.number_line for p in practices) or any(
            need.mode == "series"
            for part in outline.parts
            for ch in part.chapters
            for need in ch.interactions
        )
        errors.extend(display_errors(ctx["requirements"], outline.conventions, active))
    for issue in unmet(ctx["requirements"], practices):
        # 宣言された操作を直す担当に返す。未割当なら構成で割り当て直す。
        owners = [
            part.id
            for part in (outline.parts if outline else [])
            for chapter in part.chapters
            for need in chapter.interactions
            if need.mode == "series" and issue in unmet({"goals": [need.requirement]}, [])
        ]
        errors.append(
            dict(
                target=owners[0]
                if owners
                else (details[0].part_id if len(details) == 1 else "outline"),
                location="全体",
                problem=issue,
                fix="要件の操作と観測量を満たす節を選び、series で設計する",
            )
        )
    # 図の重なりは本文がなくても分かる。書き終えてから設計に戻さないよう、ここで動かす
    chapters = ctx["tickets"] if ctx.get("candidate") else None
    errors.extend(
        dict(
            target=part.part_id,
            location=f"{chapter_id} {section_id} #{index}",
            problem=problem,
            fix=STAGE_FIX,
        )
        for part in details
        for chapter_id, section_id, index, problem in trial_errors(
            part, services_of(node_context).renderer, chapters
        )
    )
    errors.extend(repair.avoided_wording(node_context))
    # 記録された未達は、見直しを一度だけ頼む。残っても内容のレビューに進み、確定した設計に残す
    declared = declared_gaps(store)
    asked = ctx.get("declared_asked", False) and not ctx.get("candidate")
    if not asked:
        errors.extend(declared)
    errors, outside = repair.split_errors(node_context, errors)
    write_json_atomic(
        node_context.run_dir / f"quality-plan-{ctx['round']}.json",
        dict(
            run=node_context.run_id,
            round=ctx["round"],
            parent=ctx.get("parent"),
            outline=fingerprint(outline.model_dump() if outline else {}),
            outline_round=ctx.get("outline_round"),
            detail_runs=ctx.get("detail_runs", {}),
            requirements=fingerprint(ctx["requirements"]),
            parts={p.part_id: fingerprint(p.model_dump()) for p in details},
            errors=errors,
            outside=outside,
            declared=declared,
        ),
    )
    reviewed = {"declared": declared, "declared_asked": asked or bool(declared)}
    if errors:
        return NodeResult(
            "invalid",
            updates={
                **reviewed,
                "errors": errors,
                "machine_failures": ctx.get("machine_failures", 0) + 1,
                "last_check": "machine",
            },
            attributes={"book.check.errors": len(errors)},
            **noted("plan_machine_errors", count=len(errors)),
        )
    return NodeResult("valid", updates=reviewed, **noted("plan_machine_passed"))


def unchecked(node: NodeContext) -> list[dict[str, Any]]:
    """前の査読の対象版と現在の機械検査対象を照合。失効した根拠で修正を指示しない。"""
    ctx = node.context
    old = ctx.get("review_snapshot", {})
    store = repair.view(node)
    outline = store.outline()
    current = {
        "outline": fingerprint(outline.model_dump() if outline else {}),
        **{p.part_id: fingerprint(p.model_dump()) for p in store.details()},
    }
    pending = []
    for error in ctx.get("review_errors", []):
        target = error["target"]
        changed = old.get(target) != current.get(target) or old.get("outline") != current["outline"]
        pending.append(
            dict(
                error,
                status="unchecked",
                changed=changed,
                fix="旧査読の根拠は未確認。現行版を再査読し、現在も該当する場合だけ修正",
            )
        )
    return pending


def route(node_context: NodeContext) -> NodeResult:
    """指摘の行き先を決める。構成の誤りなら構成から、部の誤りならその部だけやり直す。"""
    context = node_context.context
    errors = context.get("errors", [])
    if not errors:
        return NodeResult("passed")
    round_number = context.get("round", 1)
    # round は記録の通し番号。機械の不合格だけで査読の機会を使い切らない。
    machine = context.get("last_check") == "machine"
    count = context.get("machine_failures" if machine else "review_attempts", round_number)
    if count >= MAX_ROUNDS:
        pending = unchecked(node_context) if machine else []
        return NodeResult(
            "exhausted",
            updates={"errors": errors + [e for e in pending if e not in errors]},
            **noted("plan_exhausted", rounds=round_number),
        )
    outline = repair.view(node_context).outline()
    part_ids = [part.id for part in outline.parts] if outline else []
    targets = {error.get("target") for error in errors}
    updates: dict[str, Any] = {"round": round_number + 1}
    if context.get("candidate"):
        original = returns.planning_errors(context["candidate"], context["tickets"])
        allowed = {e["target"] for e in original}
        if all(repair.about_conventions(e) for e in errors if e.get("target") == "outline"):
            allowed.add("outline")  # 名指しされた決まりの行だけなら、構成役が直せる
        if not targets <= allowed:
            return NodeResult(
                "exhausted",
                updates={"errors": errors},
                **noted("plan_exhausted", rounds=round_number),
            )
        updates["errors"] = errors + original
    if "outline" in targets or not targets & set(part_ids):
        return NodeResult(
            "revise_outline",
            updates=updates,
            **noted("plan_revise_outline", round=round_number + 1),
        )
    updates["parts_todo"] = [part_id for part_id in part_ids if part_id in targets]
    return NodeResult(
        "revise_parts",
        updates=updates,
        **noted("plan_revise_parts", round=round_number + 1, parts=updates["parts_todo"]),
    )


def freeze_design(node_context: NodeContext) -> NodeResult:
    context = node_context.context
    store = store_of(node_context)
    if context.get("candidate"):
        design = repair.commit(node_context)
        if not design:
            return NodeResult("held", **noted("plan_held"))
        repair.receipt(node_context, design)
        version = f"v{design['version']:03d}"
        record_version(services_of(node_context), design_message(version))
        return NodeResult(
            "frozen", updates={"design_version": version}, **noted("plan_frozen", version=version)
        )
    if context.get("errors"):
        for detail in store.details():
            if use_static_alternatives(detail):
                store.save_part(detail)
    issues = list(context.get("errors", []))
    issues += [gap for gap in context.get("declared", []) if gap not in issues]
    path = store.freeze(context.get("requirements_version", 0), issues)
    progress = services_of(node_context).progress.progress()
    if progress and any(returns.awaiting_plan(c) for c in progress.chapters):
        services_of(node_context).finish.require_recheck()
    repair.receipt(node_context, store.latest_design() or {})
    record_version(services_of(node_context), design_message(path.stem))
    return NodeResult(
        "frozen",
        updates={"design_version": path.stem},
        **noted("plan_frozen", version=path.stem),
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
    versions = [path.stem for path in services.files.design_versions()]
    return {
        "title": f"設計書（確定：{versions[-1] if versions else 'まだ'}）",
        "columns": ["部", "章", "題", "節", "合格の条件"],
        "rows": rows,
    }


def plan_error(node_context: NodeContext) -> NodeResult:
    result = error_streak(node_context)
    if result.outcome == "give_up" and node_context.context.get("candidate"):
        repair.commit(node_context, rejected=True)
    return result


def register(registry: Registry) -> None:
    for function in (load_requirements, pick_part, validate_design, route, freeze_design):
        registry.function()(function)
    for name in ("outline", "detail", "review"):
        registry.function(f"{name}_error")(plan_error)
