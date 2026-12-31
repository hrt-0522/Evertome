"""直すループの役：振り分け役、直す役、内容の検査役、出典の検査役。

実行フェーズの役と同じ取り決め：直す役は原稿・図・コードだけを書き、報告を構造化した出力で返す。
2 つの検査役は書く道具を持たず、判定を構造化した出力で返す。受け取る関数が revise/rounds/ に書く。
"""

from pathlib import Path
from typing import Any

from evertome.common.files import write_json_atomic
from evertome.generation.application.agents import (
    READ_TOOLS,
    ROLE_DEFAULTS,
    ROUNDS_PER_ATTEMPT,
    WEB_TOOLS,
    check_command,
    design_of,
    ledger_text,
    output_problem,
    receives,
    reviewer_protected,
    screen_edits,
    writer_tools,
)
from evertome.generation.application.chapter_code import remove_unused_code, unused_code_section
from evertome.generation.application.phases.revise import prompts
from evertome.generation.application.phases.revise.nodes import item_of, rounds_of
from evertome.generation.application.phases.revise.schemas import (
    FIXER_REPORT,
    JUDGE_REPORT,
    REVISION_CITATION_REVIEW,
    REVISION_CONTENT_REVIEW,
    JudgeReport,
    RevisionReview,
)
from evertome.generation.application.reports import WriterReport, schema_titled
from evertome.generation.application.services import paths_of, services_of
from evertome.generation.application.site import listing_versions, quality
from evertome.generation.domain.evidence import fingerprint
from evertome.generation.domain.models import PRODUCTION, RoleModels
from evertome.generation.domain.node_notes import noted
from evertome.workflow import NodeContext, NodeResult, Role

UNJUDGED_NOTE = "判断が返ってこなかったので、届いた頼み方のまま採用した（直らなければ要確認になる）"


def position(node_context: NodeContext) -> tuple[str, int, int]:
    context = node_context.context
    return context["revision_id"], int(context["attempt"]), int(context["round"])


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
        ledger_text(node_context),
    )


@receives(JudgeReport)
def handle_judge(node_context: NodeContext, report: JudgeReport) -> NodeResult:
    services = services_of(node_context)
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
        store.apply_judgment(judgment.item_id, judgment.decision, judgment.request, reason)
        counts[judgment.decision] = counts.get(judgment.decision, 0) + 1
    for item_id in ids:
        if item_id not in returned:
            # 判断が返ってこなかったものは、人に聞かず、届いた頼み方のまま採用する
            # （同じ束を繰り返さない。直らなければ検査役が要確認にする）
            store.apply_judgment(item_id, "fix", "", UNJUDGED_NOTE)
            counts["fix"] = counts.get("fix", 0) + 1
    said = noted(
        "revise_judged",
        fix=counts.get("fix", 0),
        duplicate=counts.get("duplicate", 0),
        not_a_problem=counts.get("not_a_problem", 0),
    )
    return NodeResult("done", updates={"error_streak": 0}, **said)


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
        ledger_text(node_context),
        round_number,
        ROUNDS_PER_ATTEMPT,
        previous_results(node_context),
        check_command(),
    ) + unused_code_section(
        paths_of(node_context), design_of(node_context), node_context.context["pages"]
    )


@receives(WriterReport)
def handle_fixer(node_context: NodeContext, report: WriterReport) -> NodeResult:
    item_id, attempt, round_number = position(node_context)
    rounds_of(node_context).save_round_file(
        item_id, attempt, round_number, "fixer", report.model_dump()
    )
    pages = node_context.context["pages"]
    remove_unused_code(paths_of(node_context), design_of(node_context), pages, report.removed_files)
    return NodeResult("done", updates={"error_streak": 0}, note=report.summary[:300])


def fixer_protected(node_context: NodeContext) -> list[Path]:
    paths = paths_of(node_context)
    services = services_of(node_context)
    progress = services.progress.progress()
    others = (
        [
            path
            for ch in progress.pages()
            if ch.id not in node_context.context["pages"]
            for path in (
                paths.chapter_dir(ch.id),
                paths.code_dir / ch.id,
                *services.files.figure_sources(ch.id),
            )
        ]
        if progress
        else []
    )
    return [
        *others,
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


def runs_section(node_context: NodeContext) -> str:
    return listing_versions.section(paths_of(node_context), node_context.context["pages"])


def content_prompt(node_context: NodeContext) -> str:
    prompt = prompts.content_review_prompt(
        node_context.context["requirements"],
        design_of(node_context),
        item_of(node_context),
        ledger_text(node_context),
        diff_path_of(node_context),
        fixer_report(node_context),
        previous_review(node_context, "content"),
    ) + quality.instructions(node_context.context.get("measurements", {}), design_of(node_context))
    return prompt + runs_section(node_context)


def citation_prompt(node_context: NodeContext) -> str:
    prompt = prompts.citation_review_prompt(
        node_context.context["requirements"],
        design_of(node_context),
        item_of(node_context),
        diff_path_of(node_context),
        fixer_report(node_context),
        previous_review(node_context, "citations"),
    ) + ("\n" + quality.CITATION_SCOPE if node_context.context.get("measurements") else "")
    return prompt + runs_section(node_context)


def make_review_handler(name: str):
    @receives(RevisionReview)
    def handle(node_context: NodeContext, review: RevisionReview) -> NodeResult:
        item_id, attempt, round_number = position(node_context)
        saved = {**review.model_dump(), "passed": review.passed}
        ctx = node_context.context
        prior = (
            rounds_of(node_context).round_file(item_id, attempt, round_number, "content")
            if name == "citations"
            else None
        )
        if (not prior or prior.get("passed")) and (
            hint := quality.evidence_hint(
                design_of(node_context),
                ctx.get("measurements", {}),
                name,
                saved,
            )
        ):
            # 査読の記録だけが不備。原稿の修正周を進めず同じ担当に返す。
            rounds_of(node_context).save_round_file(
                item_id,
                attempt,
                round_number,
                f"{name}-invalid-{ctx.get('error_streak', 0)}",
                dict(review=saved, problem=hint),
            )
            failure = output_problem(node_context, hint)
            failure.updates["gate_problems"] = ["【査読】" + hint]
            return failure
        rounds_of(node_context).save_round_file(
            item_id,
            attempt,
            round_number,
            name,
            saved,
        )
        return NodeResult(
            "done",
            updates={"error_streak": 0},
            attributes={
                "evertome.review.sha256": fingerprint(saved),
                f"book.revise.{name}.passed": review.passed,
            },
            **noted(
                "revise_review_verdict",
                reviewer=name,
                verdict="passed" if review.passed else "failed",
                resolved="yes" if review.item_resolved else "no",
                errors=len(review.errors),
            ),
        )

    handle.__qualname__ = f"handle_revision_review[{name}]"
    return handle


def make_roles(models: RoleModels) -> list[Role]:
    common: dict[str, Any] = ROLE_DEFAULTS
    return [
        Role(
            "revision_judge",
            (*READ_TOOLS, *WEB_TOOLS),
            prompt=judge_prompt,
            protected_paths=reviewer_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(JudgeReport, JUDGE_REPORT),
            output_handler=handle_judge,
            model=models["revision_judge"],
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
            model=(
                PRODUCTION["writer"]
                if any(k == "writer" and v.choice.provider == "codex" for k, v in models.overrides)
                else models["writer"]
            ),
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
            output_handler=make_review_handler("content"),
            model=models["content_reviewer"],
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
            output_handler=make_review_handler("citations"),
            model=models["citation_reviewer"],
            description="直しで変わった出典が、本文の主張を支えているかを確かめる",
            **common,
        ),
    ]
