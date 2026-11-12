"""実行フェーズの役：執筆、内容の検査、出典の検査。

- 執筆は原稿・図・コードを書き、報告（台帳の候補を含む）を構造化した出力で返す
- 2 つの検査役は書く道具を持たない。判定を構造化した出力で返し、受け取る関数が write/ に書く
- 執筆が判定・進み具合・設計書を、検査役が原稿を書き換えたら、その周は無効（violated）
"""

import sys
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from textbook_creator.book.models import MODELS
from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.workspace import BookPaths
from textbook_creator.book.write import prompts
from textbook_creator.book.write.assets import assets_summary
from textbook_creator.book.write.check import chapter_plan
from textbook_creator.book.write.ledger import Ledger, render_ledger
from textbook_creator.book.write.schemas import (
    CITATION_REVIEW,
    CONTENT_REVIEW,
    Review,
    WriterReport,
    schema_titled,
)
from textbook_creator.book.write.store import WriteStore
from textbook_creator.workflow import NodeContext, NodeResult, Role

ROUNDS_PER_ATTEMPT = 2  # 1 試行あたりの「書く → 検査」の周の数（教科書のループと同じ）
MAX_ATTEMPTS = 2  # 章ごとの試行の上限。超えたら要確認にして脇に置く

READ_TOOLS = ("Read", "Glob", "Grep")
WEB_TOOLS = ("WebFetch", "WebSearch")


def check_command() -> str:
    """執筆が動かす機械の検査（ループと同じ Python で動かす）。"""
    return f"{sys.executable} -m textbook_creator chapter --book ."


def writer_tools() -> tuple[str, ...]:
    return (*READ_TOOLS, "Write", "Edit", *WEB_TOOLS, f"Bash({check_command()}:*)")


def paths_of(node_context: NodeContext) -> BookPaths:
    return BookPaths(node_context.project_root)


def design_of(node_context: NodeContext) -> dict[str, Any]:
    design = PlanStore(paths_of(node_context)).latest_design()
    assert design is not None, "設計書がない"
    return {**design, "version_name": node_context.context.get("design_version", "")}


def position(node_context: NodeContext) -> tuple[str, int, int]:
    context = node_context.context
    return context["chapter_id"], int(context["attempt"]), int(context["round"])


def invalid_output(error: ValidationError) -> NodeResult:
    return NodeResult("error", note=f"出力の形が違う：{error.errors()[0].get('msg', '')}")


# --- 執筆 ---


def previous_results(node_context: NodeContext) -> dict[str, Any]:
    """前の周（同じ試行）か、前の試行の最後の周の指摘。"""
    store = WriteStore(paths_of(node_context))
    chapter_id, attempt, round_number = position(node_context)
    if round_number > 1:
        return {
            "content": store.round_file(chapter_id, attempt, round_number - 1, "content"),
            "citations": store.round_file(chapter_id, attempt, round_number - 1, "citations"),
            "gate_problems": node_context.context.get("gate_problems", []),
        }
    progress = store.progress()
    note = progress.find(chapter_id).note if progress else ""
    if attempt > 1:
        return {
            "note": note,
            "content": store.latest_round_file(chapter_id, "content"),
            "citations": store.latest_round_file(chapter_id, "citations"),
        }
    # 合格した章を人がやり直しに戻したときは、その理由を 1 回目の試行から渡す
    return {"reopen_reason": note} if note else {}


def writer_prompt(node_context: NodeContext) -> str:
    chapter_id, attempt, round_number = position(node_context)
    design = design_of(node_context)
    return prompts.writer_prompt(
        node_context.context["requirements"],
        design,
        chapter_plan(design, chapter_id),
        render_ledger(Ledger(paths_of(node_context)).entries()),
        attempt,
        round_number,
        ROUNDS_PER_ATTEMPT,
        previous_results(node_context),
        f"{check_command()} {chapter_id}",
        assets_summary(paths_of(node_context), design),
    )


def handle_writer(node_context: NodeContext, output: Any) -> NodeResult:
    try:
        report = WriterReport.model_validate(output)
    except ValidationError as error:
        return invalid_output(error)
    chapter_id, attempt, round_number = position(node_context)
    WriteStore(paths_of(node_context)).save_round_file(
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
    ]


# --- 2 つの検査 ---


def recheck_of(node_context: NodeContext, name: str) -> dict[str, Any] | None:
    """同じ試行の 2 周目以降は再検査（前の周の判定と、書く役の差分を渡す）。"""
    chapter_id, attempt, round_number = position(node_context)
    if round_number <= 1:
        return None
    store = WriteStore(paths_of(node_context))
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
    store = WriteStore(paths_of(node_context))
    return prompts.content_review_prompt(
        node_context.context["requirements"],
        design,
        chapter_plan(design, chapter_id),
        render_ledger(Ledger(paths_of(node_context)).entries()),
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
        WriteStore(paths_of(node_context)).save_round_file(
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
            output_schema=schema_titled(Review, CITATION_REVIEW),
            output_handler=make_review_handler("citations", "出典の検査"),
            model=MODELS["citation_reviewer"],
            description="出典が本文の主張を支えているかを、資料を開いて 1 件ずつ確かめる",
            **common,
        ),
    ]
