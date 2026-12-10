"""実行フェーズの役：執筆、内容の検査、出典の検査、コードの検証。

- 執筆は原稿・図・コードを書き、報告（台帳の候補を含む）を構造化した出力で返す
- 2 つの検査役は書く道具を持たない。判定を構造化した出力で返し、受け取る関数が write/ に書く
- 執筆が判定・進み具合・設計書を、検査役が原稿を書き換えたら、その周は無効（violated）
- コードの検証役は Bash を OS のサンドボックスの中だけで使い、章のコードを動かす。書けるのは
  verify/ だけ（#68）
"""

from pathlib import Path
from typing import Any

from pydantic import ValidationError

from textbook_creator.application.agents import (
    READ_TOOLS,
    ROUNDS_PER_ATTEMPT,
    VERIFY_DOMAINS,
    VERIFY_ENV,
    VERIFY_SANDBOX,
    WEB_TOOLS,
    check_command,
    screen_edits,
    verifier_tools,
    writer_tools,
)
from textbook_creator.application.assets import assets_summary
from textbook_creator.application.checks import chapter_plan
from textbook_creator.application.models import MODELS
from textbook_creator.application.phases.write import prompts
from textbook_creator.application.phases.write.nodes import (
    code_files,
    verify_data_domains,
    verify_enabled,
)
from textbook_creator.application.reports import (
    CITATION_REVIEW,
    CODE_VERIFY,
    CONTENT_REVIEW,
    Review,
    VerifyReport,
    WriterReport,
    schema_titled,
)
from textbook_creator.application.services import services_of
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.ledger import render_ledger
from textbook_creator.workflow import NodeContext, NodeResult, Role


def paths_of(node_context: NodeContext) -> BookPaths:
    return BookPaths(node_context.project_root)


def design_of(node_context: NodeContext) -> dict[str, Any]:
    design = services_of(node_context).plan.latest_design()
    assert design is not None, "設計書がない"
    return {**design, "version_name": node_context.context.get("design_version", "")}


def position(node_context: NodeContext) -> tuple[str, int, int]:
    context = node_context.context
    return context["chapter_id"], int(context["attempt"]), int(context["round"])


def invalid_output(error: ValidationError) -> NodeResult:
    return NodeResult("error", note=f"出力の形が違う：{error.errors()[0].get('msg', '')}")


REWRITE_CONTINUES = (
    "合格しなかった前の試行の原稿・図・コード・検証の出力がそのまま残っている。"
    "一から書き直さず、それを土台に、下の残った指摘を直して仕上げる"
)


def previous_results(node_context: NodeContext) -> dict[str, Any]:
    """前の周（同じ試行）か、前の試行の最後の周の指摘。"""
    store = services_of(node_context).chapter_rounds
    chapter_id, attempt, round_number = position(node_context)
    rewrite_reason = node_context.context.get("rewrite_reason")
    if rewrite_reason and round_number <= 1:
        if not node_context.context.get("rewrite_continues"):
            # 修正のフェーズで章を書き直し始めるときは、その理由だけを渡す（前の試行の指摘は古い）
            return {"reopen_reason": rewrite_reason}
        # 同じ修正項目の前の試行の続き（#115）：理由と、前の試行の最後の周の指摘を渡す
        return {
            "reopen_reason": rewrite_reason,
            "note": REWRITE_CONTINUES,
            "content": store.latest_round_file(chapter_id, "content"),
            "citations": store.latest_round_file(chapter_id, "citations"),
            "verify": store.latest_round_file(chapter_id, "verify"),
        }
    if round_number > 1:
        return {
            "content": store.round_file(chapter_id, attempt, round_number - 1, "content"),
            "citations": store.round_file(chapter_id, attempt, round_number - 1, "citations"),
            "gate_problems": node_context.context.get("gate_problems", []),
            "verify": store.round_file(chapter_id, attempt, round_number - 1, "verify"),
        }
    progress = services_of(node_context).progress.progress()
    note = progress.find(chapter_id).note if progress else ""
    if attempt > 1:
        return {
            "note": note,
            "content": store.latest_round_file(chapter_id, "content"),
            "citations": store.latest_round_file(chapter_id, "citations"),
            "verify": store.latest_round_file(chapter_id, "verify"),
        }
    # 進み具合の注記（人が書いた理由など）があれば、1 回目の試行から渡す
    return {"reopen_reason": note} if note else {}


def writer_prompt(node_context: NodeContext) -> str:
    chapter_id, attempt, round_number = position(node_context)
    design = design_of(node_context)
    return prompts.writer_prompt(
        node_context.context["requirements"],
        design,
        chapter_plan(design, chapter_id),
        render_ledger(services_of(node_context).ledger.entries()),
        attempt,
        round_number,
        ROUNDS_PER_ATTEMPT,
        previous_results(node_context),
        f"{check_command()} {chapter_id}",
        assets_summary(paths_of(node_context), design),
        verify_enabled(paths_of(node_context)),
    )


def handle_writer(node_context: NodeContext, output: Any) -> NodeResult:
    try:
        report = WriterReport.model_validate(output)
    except ValidationError as error:
        return invalid_output(error)
    chapter_id, attempt, round_number = position(node_context)
    services_of(node_context).chapter_rounds.save_round_file(
        chapter_id, attempt, round_number, "writer", report.model_dump()
    )
    return NodeResult(
        "done",
        updates={"error_streak": 0},
        attributes={
            "book.write.ledger_candidates": len(report.ledger_candidates),
            "book.write.plan_problems": len(report.plan_problems),
        },
        note=report.summary[:300],
    )


def writer_protected(node_context: NodeContext) -> list[Path]:
    paths = paths_of(node_context)
    return [
        paths.write_dir,
        paths.design_dir,
        paths.requirements_dir,
        paths.assets_dir,
        paths.revise_dir,
        paths.meta_path,
        paths.verify_dir,  # 検証役の出力は読むだけ（値を作って書き込ませない。#91）
    ]


def recheck_of(node_context: NodeContext, name: str) -> dict[str, Any] | None:
    """同じ試行の 2 周目以降は再検査（前の周の判定と、書く役の差分を渡す）。"""
    chapter_id, attempt, round_number = position(node_context)
    if round_number <= 1:
        return None
    store = services_of(node_context).chapter_rounds
    previous = store.round_file(chapter_id, attempt, round_number - 1, name)
    if previous is None:
        return None
    diff_path = store.round_dir(chapter_id, attempt, round_number) / "changes.diff"
    return {
        "previous": previous,
        "diff_path": diff_path.relative_to(node_context.project_root).as_posix(),
    }


def content_prompt(node_context: NodeContext) -> str:
    chapter_id, attempt, round_number = position(node_context)
    design = design_of(node_context)
    store = services_of(node_context).chapter_rounds
    return prompts.content_review_prompt(
        node_context.context["requirements"],
        design,
        chapter_plan(design, chapter_id),
        render_ledger(services_of(node_context).ledger.entries()),
        store.round_file(chapter_id, attempt, round_number, "writer"),
        recheck_of(node_context, "content"),
    )


def citation_prompt(node_context: NodeContext) -> str:
    chapter_id, _, _ = position(node_context)
    design = design_of(node_context)
    return prompts.citation_review_prompt(
        node_context.context["requirements"],
        design,
        chapter_plan(design, chapter_id),
        recheck_of(node_context, "citations"),
    )


def make_review_handler(name: str, label: str):
    def handle(node_context: NodeContext, output: Any) -> NodeResult:
        try:
            review = Review.model_validate(output)
        except ValidationError as error:
            return invalid_output(error)
        chapter_id, attempt, round_number = position(node_context)
        services_of(node_context).chapter_rounds.save_round_file(
            chapter_id,
            attempt,
            round_number,
            name,
            {**review.model_dump(), "passed": review.passed},
        )
        return NodeResult(
            "done",
            updates={"error_streak": 0},
            attributes={
                f"book.review.{name}.passed": review.passed,
                f"book.review.{name}.errors": len(review.errors),
            },
            note=(
                f"{label}：{'合格' if review.passed else '不合格'}（誤り {len(review.errors)} 件）"
            ),
        )

    handle.__qualname__ = f"handle_review[{name}]"
    return handle


def reviewer_protected(node_context: NodeContext) -> list[Path]:
    paths = paths_of(node_context)
    return [
        paths.manuscript_dir,
        paths.figures_dir,
        paths.code_dir,
        paths.assets_dir,
        paths.write_dir,
        paths.design_dir,
        paths.requirements_dir,
        paths.revise_dir,
    ]


def verify_prompt(node_context: NodeContext) -> str:
    chapter_id, _, _ = position(node_context)
    design = design_of(node_context)
    return prompts.verify_prompt(
        node_context.context["requirements"],
        design,
        chapter_plan(design, chapter_id),
        code_files(paths_of(node_context), chapter_id),
        (*VERIFY_DOMAINS, *book_domains(node_context)),
    )


def book_domains(node_context: NodeContext) -> list[str]:
    """本ごとに許したデータの置き場（サンドボックスの通信先に足す。#91）。"""
    return verify_data_domains(paths_of(node_context))


def handle_verify(node_context: NodeContext, output: Any) -> NodeResult:
    try:
        report = VerifyReport.model_validate(output)
    except ValidationError as error:
        return invalid_output(error)
    chapter_id, attempt, round_number = position(node_context)
    failed = [run for run in report.runs if run.exit_code != 0]
    passed = not failed and not report.problems
    services_of(node_context).chapter_rounds.save_round_file(
        chapter_id,
        attempt,
        round_number,
        "verify",
        {**report.model_dump(), "passed": passed},
    )
    return NodeResult(
        "done",
        updates={"error_streak": 0},
        attributes={
            "book.verify.runs": len(report.runs),
            "book.verify.failed": len(failed),
            "book.verify.problems": len(report.problems),
        },
        note=(
            f"コードの検証：{'成功' if passed else '失敗'}（動かした {len(report.runs)} 件・"
            f"失敗 {len(failed)} 件・直してほしいこと {len(report.problems)} 件）"
        ),
    )


def verifier_protected(node_context: NodeContext) -> list[Path]:
    """検証役が書けるのは verify/ だけ（Bash の書き込みは前後の比較で取り決め違反にする）。"""
    return reviewer_protected(node_context) + [paths_of(node_context).meta_path]


def make_roles() -> list[Role]:
    common: dict[str, Any] = {
        # 個人の設定も本のフォルダの設定も読まない（要るものはすべてプロンプトで渡す）
        "setting_sources": (),
        "max_turns": 500,
        "max_budget_usd": 60.0,
    }
    return [
        Role(
            "writer",
            writer_tools(),
            prompt=writer_prompt,
            protected_paths=writer_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(WriterReport, "WriterReport"),
            output_handler=handle_writer,
            model=MODELS["writer"],
            description="章の原稿・図・コードを書き、前の周の誤りを直す（検査役は呼ばない）",
            **common,
        ),
        Role(
            "content_reviewer",
            READ_TOOLS,
            prompt=content_prompt,
            protected_paths=reviewer_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(Review, CONTENT_REVIEW),
            output_handler=make_review_handler("content", "内容の検査"),
            model=MODELS["content_reviewer"],
            description="内容・構成・文体・図と、台帳の候補を検査する（誤りと改善を分けて返す）",
            **common,
        ),
        Role(
            "citation_reviewer",
            (*READ_TOOLS, *WEB_TOOLS),
            prompt=citation_prompt,
            protected_paths=reviewer_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(Review, CITATION_REVIEW),
            output_handler=make_review_handler("citations", "出典の検査"),
            model=MODELS["citation_reviewer"],
            description="出典が本文の主張を支えているかを、資料を開いて 1 件ずつ確かめる",
            **common,
        ),
        Role(
            "code_verifier",
            verifier_tools(),
            prompt=verify_prompt,
            protected_paths=verifier_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(VerifyReport, CODE_VERIFY),
            output_handler=handle_verify,
            model=MODELS["code_verifier"],
            description=(
                "章のコードをサンドボックスで動かして確かめる（外のサービスは作り物に差し替える）"
            ),
            sandbox=VERIFY_SANDBOX,
            extra_domains=book_domains,
            env=VERIFY_ENV,
            **common,
        ),
    ]
