"""実行フェーズの役：執筆、内容の検査、出典の検査、コードの検証。

- 執筆は原稿・図・コードを書き、報告（台帳の候補を含む）を構造化した出力で返す
- 2 つの検査役は書く道具を持たない。判定を構造化した出力で返し、受け取る関数が write/ に書く
- 執筆が判定・進み具合・設計書を、検査役が原稿を書き換えたら、その周は無効（violated）
- コードの検証役は Bash を OS のサンドボックスの中だけで使い、章のコードを動かす。書けるのは
  verify/ だけ（#68）
"""

from pathlib import Path
from typing import Any

from evertome.generation.application import review_returns as returns
from evertome.generation.application.agents import (
    READ_TOOLS,
    ROLE_DEFAULTS,
    ROUNDS_PER_ATTEMPT,
    VERIFY_DOMAINS,
    VERIFY_ENV,
    VERIFY_SANDBOX,
    WEB_TOOLS,
    check_command,
    design_of,
    ledger_text,
    output_problem,
    receives,
    reviewer_protected,
    screen_edits,
    verifier_tools,
    writer_tools,
)
from evertome.generation.application.assets import assets_summary
from evertome.generation.application.chapter_code import remove_unused_code, unused_code_section
from evertome.generation.application.checks import chapter_plan
from evertome.generation.application.phases.write import prompts
from evertome.generation.application.phases.write.nodes import (
    code_files,
    saved_log,
)
from evertome.generation.application.reports import (
    CITATION_REVIEW,
    CODE_VERIFY,
    CONTENT_REVIEW,
    Review,
    VerifyReport,
    WriterReport,
    schema_titled,
)
from evertome.generation.application.review_returns import describe
from evertome.generation.application.services import paths_of, services_of, settings_of
from evertome.generation.application.site import listing_versions, quality
from evertome.generation.domain.evidence import fingerprint
from evertome.generation.domain.models import RoleModels
from evertome.generation.domain.node_notes import noted
from evertome.workflow import NodeContext, NodeResult, Role


def position(node_context: NodeContext) -> tuple[str, int, int]:
    context = node_context.context
    return context["chapter_id"], int(context["attempt"]), int(context["round"])


REWRITE_CONTINUES = (
    "合格しなかった前の試行の原稿・図・コード・検証の出力がそのまま残っている。"
    "一から書き直さず、それを土台に、下の残った指摘を直して仕上げる"
)


def previous_results(node_context: NodeContext) -> dict[str, Any]:
    """前の周（同じ試行）か、前の試行の最後の周の指摘。"""
    store = services_of(node_context).chapter_rounds
    chapter_id, attempt, round_number = position(node_context)
    if attempt == 1 and round_number == 1 and node_context.context.get("returned"):
        return {
            "reopen_reason": "再承認された設計に合わせ、本文・出典の指摘を直す。組立は変更しない。",
            "gate_problems": [
                describe(e) for e in node_context.context["returned"] if e["owner"] != "assembly"
            ],
        }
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
        ledger_text(node_context),
        attempt,
        round_number,
        ROUNDS_PER_ATTEMPT,
        previous_results(node_context),
        f"{check_command()} {chapter_id}",
        assets_summary(paths_of(node_context), design),
        settings_of(services_of(node_context)).verify_code,
    ) + unused_code_section(paths_of(node_context), design, [chapter_id])


@receives(WriterReport)
def handle_writer(node_context: NodeContext, report: WriterReport) -> NodeResult:
    chapter_id, attempt, round_number = position(node_context)
    services_of(node_context).chapter_rounds.save_round_file(
        chapter_id, attempt, round_number, "writer", report.model_dump()
    )
    removed = remove_unused_code(
        paths_of(node_context), design_of(node_context), [chapter_id], report.removed_files
    )
    return NodeResult(
        "done",
        updates={"error_streak": 0},
        attributes={
            "book.write.ledger_candidates": len(report.ledger_candidates),
            "book.write.plan_problems": len(report.plan_problems),
            "book.write.removed_files": len(removed),
        },
        note=report.summary[:300],
    )


def writer_protected(node_context: NodeContext) -> list[Path]:
    paths = paths_of(node_context)
    s = services_of(node_context)
    chapter = node_context.context["chapter_id"]
    progress = s.progress.progress()
    others = (
        [
            path
            for ch in progress.pages()
            if ch.id != chapter
            for path in [
                paths.chapter_dir(ch.id),
                paths.code_dir / ch.id,
                *s.files.figure_sources(ch.id),
            ]
        ]
        if progress
        else []
    )
    return [
        *others,
        paths.write_dir,
        paths.design_dir,
        paths.requirements_dir,
        paths.assets_dir,
        paths.revise_dir,
        paths.meta_path,
        paths.verify_dir,  # 検証役の出力は読むだけ（値を作って書き込ませない。#91）
    ]


def recheck_of(node_context: NodeContext, name: str) -> dict[str, Any] | None:
    """同じ試行の 2 周目以降は再検査（前の周の判定と、書く役の差分を渡す）。

    1 周目は章全体を見る。前の試行があれば、その判定だけを参考に渡す。
    """
    chapter_id, attempt, round_number = position(node_context)
    store = services_of(node_context).chapter_rounds
    if round_number <= 1:
        earlier = store.earlier_review(chapter_id, name)
        return {"previous": earlier} if earlier else None
    previous = store.round_file(chapter_id, attempt, round_number - 1, name)
    if previous is None:
        return None
    diff_path = store.round_dir(chapter_id, attempt, round_number) / "changes.diff"
    return {
        "previous": previous,
        "diff_path": diff_path.relative_to(node_context.project_root).as_posix(),
    }


def recheck_requests(node: NodeContext) -> dict[str, str]:
    return {
        e["revision"]: describe(e) for e in node.context.get("returned", []) if e.get("revision")
    }


def request_prompt(node: NodeContext) -> str:
    if requests := recheck_requests(node):
        return (
            "\n再計画後の章全体と元依頼を照合。初回も previous_error_checks の "
            "previous_error に依頼IDだけ、fixed に判定、note に根拠を記録。"
            "未解消は errors にも記載。" + str(requests)
        )
    return ""


def assembly_prompt(node: NodeContext) -> str:
    found = {returns.assembly_id(e): describe(e) for e in returns.assembly_findings(node.context)}
    if not found:
        return ""
    return (
        "\n\n## 前に出た【組立】の指摘\n\n道具が直って、もう起きていないことがある。"
        "初回の検査でも、いまのページと図を開いて 1 件ずつ確かめ、previous_error_checks の "
        "previous_error に ID だけ、fixed に判定、note に見た場所と根拠を書く。"
        "残っていれば errors にも書く。\n" + "\n".join(f"- {k}：{v}" for k, v in found.items())
    )


def content_prompt(node_context: NodeContext) -> str:
    chapter_id, attempt, round_number = position(node_context)
    design = design_of(node_context)
    store = services_of(node_context).chapter_rounds
    return (
        prompts.content_review_prompt(
            node_context.context["requirements"],
            design,
            chapter_plan(design, chapter_id),
            ledger_text(node_context),
            store.round_file(chapter_id, attempt, round_number, "writer"),
            recheck_of(node_context, "content"),
        )
        + request_prompt(node_context)
        + assembly_prompt(node_context)
        + "\n組み立て時の教材指摘（本文と照合）："
        + str(node_context.context.get("practice_errors", []))
        + quality.instructions(node_context.context.get("measurements", {}), design)
        + listing_versions.section(paths_of(node_context), [chapter_id])
        + unused_code_section(paths_of(node_context), design, [chapter_id])
        + "\n".join(
            x
            for x in node_context.context.get("gate_problems", [])
            if "査読値" in x or "learning_checks" in x
        )
    )


def citation_prompt(node_context: NodeContext) -> str:
    chapter_id, _, _ = position(node_context)
    design = design_of(node_context)
    return (
        prompts.citation_review_prompt(
            node_context.context["requirements"],
            design,
            chapter_plan(design, chapter_id),
            recheck_of(node_context, "citations"),
        )
        + request_prompt(node_context)
        + listing_versions.section(paths_of(node_context), [chapter_id])
        + ("\n" + quality.CITATION_SCOPE if node_context.context.get("measurements") else "")
    )


def make_review_handler(name: str):
    @receives(Review)
    def handle(node_context: NodeContext, review: Review) -> NodeResult:
        chapter_id, attempt, round_number = position(node_context)
        if review.passed and (requests := recheck_requests(node_context)):
            checks = [check.model_dump() for check in review.previous_error_checks]
            missing = requests.keys() - returns.confirmed_ids(checks, set(requests))
            if missing or not review.scope.strip():
                short = "、".join(sorted(missing)) or "全体"
                return output_problem(
                    node_context,
                    f"元依頼の確認が不足（{short}）。"
                    "章全体を確認し依頼IDごとに判定と根拠を記録。"
                    "合格に必要な未確認は errors に入れる。",
                )
        saved = {**review.model_dump(), "passed": review.passed}
        services_of(node_context).chapter_rounds.save_round_file(
            chapter_id,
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
                f"book.review.{name}.passed": review.passed,
                f"book.review.{name}.errors": len(review.errors),
            },
            **noted(
                "review_verdict",
                reviewer=name,
                verdict="passed" if review.passed else "failed",
                errors=len(review.errors),
            ),
        )

    handle.__qualname__ = f"handle_review[{name}]"
    return handle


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
    return list(settings_of(services_of(node_context)).verify_domains)


@receives(VerifyReport)
def handle_verify(node_context: NodeContext, report: VerifyReport) -> NodeResult:
    chapter_id, attempt, round_number = position(node_context)
    # 出力のファイルがない報告は検証役の書き漏らし。執筆の試行を落とさず、検証役をやり直す（#326）
    unsaved = [run.log for run in report.runs if not saved_log(node_context.project_root, run.log)]
    if unsaved:
        return NodeResult(
            "error",
            **noted("write_verify_unsaved", files=unsaved),
        )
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
        **noted(
            "write_verify_result",
            outcome="succeeded" if passed else "failed",
            runs=len(report.runs),
            failed=len(failed),
            problems=len(report.problems),
        ),
    )


def verifier_protected(node_context: NodeContext) -> list[Path]:
    """検証役が書けるのは verify/ だけ（Bash の書き込みは前後の比較で取り決め違反にする）。"""
    return reviewer_protected(node_context) + [paths_of(node_context).meta_path]


def make_roles(models: RoleModels) -> list[Role]:
    common: dict[str, Any] = ROLE_DEFAULTS
    return [
        Role(
            "writer",
            writer_tools(),
            prompt=writer_prompt,
            protected_paths=writer_protected,
            shared_paths=screen_edits,
            output_schema=schema_titled(WriterReport, "WriterReport"),
            output_handler=handle_writer,
            model=models["writer"],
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
            output_handler=make_review_handler("content"),
            model=models["content_reviewer"],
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
            output_handler=make_review_handler("citations"),
            model=models["citation_reviewer"],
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
            model=models["code_verifier"],
            description=(
                "章のコードをサンドボックスで動かして確かめる（外のサービスは作り物に差し替える）"
            ),
            sandbox=VERIFY_SANDBOX,
            extra_domains=book_domains,
            env=VERIFY_ENV,
            **common,
        ),
    ]
