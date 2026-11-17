"""直すループの役：振り分け役、直す役、内容の検査役、出典の検査役。

実行フェーズの役と同じ取り決め：直す役は原稿・図・コードだけを書き、報告を構造化した出力で返す。
2 つの検査役は書く道具を持たず、判定を構造化した出力で返す。受け取る関数が revise/rounds/ に書く。
"""

from pathlib import Path
from typing import Any

from pydantic import ValidationError

from textbook_creator.application.agents import (
    READ_TOOLS,
    ROUNDS_PER_ATTEMPT,
    WEB_TOOLS,
    check_command,
    screen_edits,
    writer_tools,
)
from textbook_creator.application.models import MODELS
from textbook_creator.application.phases.revise import prompts
from textbook_creator.application.phases.revise.nodes import item_of, paths_of, rounds_of
from textbook_creator.application.phases.revise.schemas import (
    FIXER_REPORT,
    JUDGE_REPORT,
    REVISION_CITATION_REVIEW,
    REVISION_CONTENT_REVIEW,
    JudgeReport,
    RevisionReview,
)
from textbook_creator.application.reports import WriterReport, schema_titled
from textbook_creator.application.services import services_of
from textbook_creator.common.files import write_json_atomic
from textbook_creator.domain.ledger import render_ledger
from textbook_creator.workflow import NodeContext, NodeResult, Role


def design_of(node_context: NodeContext) -> dict[str, Any]:
    design = services_of(node_context).plan.latest_design()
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


def judge_prompt(node_context: NodeContext) -> str:
    store = services_of(node_context).revisions
    ids = list(node_context.context["judge_ids"])
    items = [store.find(item_id) for item_id in ids]
    others = [
        item for item in store.items() if item.id not in ids and item.status not in ("declined",)
    ]
    return prompts.judge_prompt(
        node_context.context["requirements"],
        design_of(node_context),
        items,
        others,
        render_ledger(services_of(node_context).ledger.entries()),
    )


def handle_judge(node_context: NodeContext, output: Any) -> NodeResult:
    services = services_of(node_context)
    try:
        report = JudgeReport.model_validate(output)
    except ValidationError as error:
        return invalid_output(error)
    paths = paths_of(node_context)
    store = services.revisions
    ids = list(node_context.context["judge_ids"])
    write_json_atomic(paths.revise_dir / "judgments" / f"{ids[0]}.json", report.model_dump())
    counts: dict[str, int] = {}
    returned = set()
    for judgment in report.judgments:
        if judgment.item_id not in ids or judgment.item_id in returned:
            continue  # 渡していない項目・2 回目の判断は使わない
        returned.add(judgment.item_id)
        reason = judgment.reason
        if judgment.decision == "duplicate" and judgment.duplicate_of:
            reason = f"{judgment.duplicate_of} と同じ問題。{reason}"
        store.apply_judgment(
            judgment.item_id, judgment.decision, judgment.request, judgment.ask, reason
        )
        counts[judgment.decision] = counts.get(judgment.decision, 0) + 1
    for item_id in ids:
        if (
            item_id not in returned
        ):  # 判断が返ってこなかったものは、人に回す（同じ束を繰り返さない）
            store.apply_judgment(
                item_id,
                "ask",
                "",
                "振り分け役が判断を返さなかった。直すか見送るかを決めてください",
                "",
            )
            counts["ask"] = counts.get("ask", 0) + 1
    labels = {
        "fix": "採用",
        "duplicate": "重複",
        "not_a_problem": "問題なし",
        "ask": "あなたに確認",
    }
    note = "、".join(f"{labels[name]} {count} 件" for name, count in counts.items())
    return NodeResult("done", updates={"error_streak": 0}, note=note)


def judge_protected(node_context: NodeContext) -> list[Path]:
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
        render_ledger(services_of(node_context).ledger.entries()),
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
        render_ledger(services_of(node_context).ledger.entries()),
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
            "revision_judge",
            (*READ_TOOLS, *WEB_TOOLS),
            prompt=judge_prompt,
            protected_paths=judge_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(JudgeReport, JUDGE_REPORT),
            output_handler=handle_judge,
            model=MODELS["revision_judge"],
            description="読者と仕上げから届いた候補を、直し方を決めて採用するか、著者に聞くかに振り分ける",
            **common,
        ),
        Role(
            "fixer",
            writer_tools(),
            prompt=fixer_prompt,
            protected_paths=fixer_protected,
            shared_paths=screen_edits,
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
            shared_paths=screen_edits,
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
            shared_paths=screen_edits,
            output_schema=schema_titled(RevisionReview, REVISION_CITATION_REVIEW),
            output_handler=make_review_handler("citations", "出典の検査"),
            model=MODELS["citation_reviewer"],
            description="直しで変わった出典が、本文の主張を支えているかを確かめる",
            **common,
        ),
    ]
