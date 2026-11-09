"""実行フェーズの関数ノード（決まった手順。エージェントは使わない）。

進み具合と台帳を書き換えるのはここだけにする。
"""

from pathlib import Path
from typing import Any

from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.requirements import IntakeStore
from textbook_creator.book.workspace import BookPaths
from textbook_creator.book.write.assets import missing_assets
from textbook_creator.book.write.check import check_chapter
from textbook_creator.book.write.ledger import Ledger, initial_entries
from textbook_creator.book.write.render import renderer_for
from textbook_creator.book.write.roles import MAX_ATTEMPTS, ROUNDS_PER_ATTEMPT
from textbook_creator.book.write.schemas import WriterReport
from textbook_creator.book.write.site import build_all_pages
from textbook_creator.book.write.store import (
    STATUS_LABELS,
    ChapterProgress,
    Progress,
    WriteStore,
    digest,
)
from textbook_creator.engine import NodeContext, NodeResult, Registry
from textbook_creator.engine.agents.executor import file_stamps

MAX_ERROR_STREAK = 3  # セッションのエラーが続いたときに試し直す回数
VIOLATION_NOTE = "役割の取り決め違反で無効（執筆が判定や設計書を、または検査役が原稿を書き換えた）"
SESSION_ERROR_NOTE = "エージェントのセッションのエラーが続いた（セッションのログを確かめる）"


def paths_of(node_context: NodeContext) -> BookPaths:
    return BookPaths(node_context.project_root)


def store_of(node_context: NodeContext) -> WriteStore:
    return WriteStore(paths_of(node_context))


# ---- 本のグラフ ----


def build_progress(design: dict[str, Any], version_name: str, old: Progress | None) -> Progress:
    """設計書から進み具合を作る。前の進み具合で、中身の変わらない章は状態をそのまま残す。"""
    details = {
        detail["chapter_id"]: detail
        for part_detail in design.get("parts", [])
        for detail in part_detail.get("chapters", [])
    }
    previous = {chapter.id: chapter for chapter in old.chapters} if old else {}
    chapters = []
    for part in design["outline"]["parts"]:
        for chapter in part["chapters"]:
            plan_digest = digest({"chapter": chapter, "detail": details.get(chapter["id"])})
            kept = previous.get(chapter["id"])
            if kept and kept.plan_digest == plan_digest:
                chapters.append(kept.model_copy(update={"title": chapter["title"]}))
            else:
                chapters.append(
                    ChapterProgress(
                        id=chapter["id"],
                        title=chapter["title"],
                        part_id=part["id"],
                        plan_digest=plan_digest,
                    )
                )
    return Progress(design_version=version_name, chapters=chapters)


def load_design(node_context: NodeContext) -> NodeResult:
    paths = paths_of(node_context)
    design = PlanStore(paths).latest_design()
    requirements = IntakeStore(paths.requirements_dir).latest()
    if design is None or requirements is None:
        return NodeResult("missing", note="確定した設計書がない（先に計画を動かす）")
    version_name = f"v{design['version']:03d}"
    store = store_of(node_context)
    old = store.progress()
    progress = build_progress(design, version_name, old)
    if old is not None:
        kept = {chapter.id for chapter in progress.chapters if chapter.attempts}
        for chapter in old.chapters:
            if chapter.id not in kept and chapter.attempts:
                store.set_aside_rounds(chapter.id, old.design_version)
    store.save_progress(progress)
    ledger = Ledger(paths)
    if not paths.ledger_path.exists():
        ledger.save(initial_entries(design["outline"]))
    counts = progress.counts()
    return NodeResult(
        "ready",
        updates={"requirements": requirements, "design_version": version_name, "error_streak": 0},
        attributes={"book.write.chapters": len(progress.chapters)},
        note=(
            f"設計書 {version_name}：{len(progress.chapters)} 章"
            f"（合格 {counts['passed']}、要確認 {counts['needs_human']}、"
            f"これから {counts['todo']}）"
        ),
    )


def refresh_waiting(paths: BookPaths, progress: Progress) -> list[str]:
    """これからの章ごとに、まだ置かれていない素材を見直す。素材待ちになった章を返す。"""
    design = PlanStore(paths).latest_design()
    waiting = []
    for chapter in progress.chapters:
        if chapter.status != "todo":
            continue
        missing = missing_assets(paths, design, chapter.id) if design else []
        chapter.waiting_for = [asset.id for asset in missing]
        if missing:
            waiting.append(chapter.id)
    return waiting


def pick_chapter(node_context: NodeContext) -> NodeResult:
    """次に書く章を選ぶ。要る素材がまだ置かれていない章は書かずに後回しにする。"""
    store = store_of(node_context)
    progress = store.progress()
    if progress is None:
        return NodeResult("none_left", note="これからの章はない")
    waiting = refresh_waiting(paths_of(node_context), progress)
    store.save_progress(progress)
    chapter = progress.next_todo()
    waiting_text = f"（素材待ちで後回し：{'、'.join(waiting)}）" if waiting else ""
    if chapter is None:
        return NodeResult("none_left", note=f"これからの章はない{waiting_text}")
    return NodeResult(
        "found",
        updates={
            "chapter_id": chapter.id,
            "attempt": chapter.attempts + 1,
            "round": 0,
            "gate_problems": [],
            "failure_reason": None,
            "error_streak": 0,
        },
        note=f"{chapter.id} {chapter.title}（{chapter.attempts + 1} 回目の試行）{waiting_text}",
    )


def last_writer_report(node_context: NodeContext) -> WriterReport | None:
    context = node_context.context
    data = store_of(node_context).round_file(
        context["chapter_id"], int(context["attempt"]), int(context["round"]), "writer"
    )
    return WriterReport.model_validate(data) if data else None


def refresh_index(node_context: NodeContext) -> None:
    design = PlanStore(paths_of(node_context)).latest_design()
    if design is not None:
        build_all_pages(paths_of(node_context), design["outline"])


def record_passed(node_context: NodeContext) -> NodeResult:
    """合格を記録し、最後の周の台帳の候補を台帳に入れる（矛盾したものは入れずに残す）。"""
    chapter_id = node_context.context["chapter_id"]
    store = store_of(node_context)
    progress = store.progress()
    assert progress is not None
    chapter = progress.find(chapter_id)
    chapter.status = "passed"
    chapter.attempts += 1
    chapter.note = "機械の検査と 2 つの検査役に合格（人はまだ読んでいない）"
    report = last_writer_report(node_context)
    added, conflicts = Ledger(paths_of(node_context)).merge(
        chapter_id, report.ledger_candidates if report else []
    )
    if conflicts:
        chapter.note += f"。台帳と矛盾した候補 {len(conflicts)} 件（write/conflicts.md）"
    store.save_progress(progress)
    refresh_index(node_context)
    return NodeResult(
        "recorded",
        attributes={"book.ledger.added": len(added), "book.ledger.conflicts": len(conflicts)},
        note=f"{chapter_id} → 合格（台帳に {len(added)} 件、矛盾 {len(conflicts)} 件）",
    )


def record_failed(node_context: NodeContext) -> NodeResult:
    """不合格を記録する。試行の上限に達したら要確認にして脇に置く（ほかの章を進める）。"""
    context = node_context.context
    chapter_id = context["chapter_id"]
    store = store_of(node_context)
    progress = store.progress()
    assert progress is not None
    chapter = progress.find(chapter_id)
    chapter.attempts += 1
    problems = context.get("gate_problems") or []
    chapter.note = context.get("failure_reason") or "；".join(problems[:5]) or "不合格"
    if chapter.attempts >= MAX_ATTEMPTS:
        chapter.status = "needs_human"
    store.save_progress(progress)
    refresh_index(node_context)
    return NodeResult(
        "recorded", note=f"{chapter_id} → {STATUS_LABELS[chapter.status]}（{chapter.note[:200]}）"
    )


def summarize(node_context: NodeContext) -> NodeResult:
    progress = store_of(node_context).progress()
    assert progress is not None
    refresh_index(node_context)
    counts = progress.counts()
    waiting = progress.waiting_count()
    note = f"合格 {counts['passed']} 章、要確認 {counts['needs_human']} 章"
    if waiting:
        note += f"、素材待ち {waiting} 章（画面の「あなたがやること」の手順で素材を置く）"
    if counts["needs_human"] or waiting:
        return NodeResult("some_set_aside", note=note)
    return NodeResult("all_passed", note=note)


# ---- 章の試行のグラフ ----


def prepare_round(node_context: NodeContext) -> NodeResult:
    """周を 1 進め、書く前の原稿を写す（再検査の差分の元）。"""
    context = node_context.context
    round_number = int(context.get("round", 0)) + 1
    store_of(node_context).snapshot(context["chapter_id"], int(context["attempt"]), round_number)
    return NodeResult(
        "ready", updates={"round": round_number, "error_streak": 0}, note=f"{round_number} 周目"
    )


def materials_digest(paths: BookPaths, chapter_id: str) -> str:
    return digest(file_stamps(paths.chapter_materials(chapter_id)))


def machine_check(root: Path, chapter_id: str) -> list[str]:
    """1 章の書き出しと機械の検査（関門と、執筆が動かす textbook chapter の両方が使う）。"""
    paths = BookPaths(root)
    design = PlanStore(paths).latest_design()
    if design is None:
        return ["確定した設計書がない"]
    return check_chapter(
        paths,
        design,
        chapter_id,
        Ledger(paths).entries(),
        renderer_for(paths),
    )


def run_machine_check(node_context: NodeContext) -> list[str]:
    return machine_check(node_context.project_root, node_context.context["chapter_id"])


def prepare_review(node_context: NodeContext) -> NodeResult:
    """書く役の変更の差分を作り（再検査の範囲）、ページと図を書き出す（検査役が見る）。"""
    context = node_context.context
    chapter_id = context["chapter_id"]
    _, summary = store_of(node_context).write_diff(
        chapter_id, int(context["attempt"]), int(context["round"])
    )
    problems = run_machine_check(node_context)
    return NodeResult(
        "ready",
        updates={"materials_digest": materials_digest(paths_of(node_context), chapter_id)},
        attributes={"book.check.problems": len(problems)},
        note=f"{summary}。機械の検査：{'問題なし' if not problems else f'{len(problems)} 件'}",
    )


def gate(node_context: NodeContext) -> NodeResult:
    """合否を決める：機械の検査、2 つの検査役の判定、検査のあとに原稿が変わっていないか。"""
    context = node_context.context
    chapter_id, attempt, round_number = (
        context["chapter_id"],
        int(context["attempt"]),
        int(context["round"]),
    )
    store = store_of(node_context)
    problems = run_machine_check(node_context)
    for name, label in (("content", "内容の検査"), ("citations", "出典の検査")):
        review = store.round_file(chapter_id, attempt, round_number, name)
        if review is None:
            problems.append(f"{label}の判定がない")
        elif not review.get("passed"):
            problems.append(f"{label}が合格にしていない（誤り {len(review.get('errors', []))} 件）")
    if materials_digest(paths_of(node_context), chapter_id) != context.get("materials_digest"):
        problems.append("検査のあとに原稿・図・コードが変わった（再検査が要る）")
    if not problems:
        return NodeResult("passed", updates={"gate_problems": []}, note="合格")
    return NodeResult(
        "failed",
        updates={"gate_problems": problems, "failure_reason": "；".join(problems[:5])},
        attributes={"book.gate.problems": len(problems)},
        note=f"不合格：{'；'.join(problems[:3])[:300]}",
    )


def mark_invalid(node_context: NodeContext) -> NodeResult:
    return NodeResult("set", updates={"failure_reason": VIOLATION_NOTE}, note=VIOLATION_NOTE)


def error_streak(node_context: NodeContext) -> NodeResult:
    """セッションのエラーを数える。続けば、この試行を不合格にする。"""
    streak = int(node_context.context.get("error_streak", 0)) + 1
    if streak > MAX_ERROR_STREAK:
        return NodeResult(
            "give_up", updates={"failure_reason": SESSION_ERROR_NOTE}, note=SESSION_ERROR_NOTE
        )
    return NodeResult(
        "retry", updates={"error_streak": streak}, note=f"エラー（{streak} 回目）。試し直す"
    )


def rounds_left(context: dict[str, Any]) -> bool:
    return int(context.get("round", 0)) < ROUNDS_PER_ATTEMPT


def domain_view(root) -> dict[str, Any] | None:
    """実行フェーズの状態の表。進み具合がなければ None。"""
    progress = WriteStore(BookPaths(root)).progress()
    if progress is None:
        return None
    counts = progress.counts()
    return {
        "title": (
            f"章の状態（設計書 {progress.design_version}。合格 {counts['passed']}・"
            f"要確認 {counts['needs_human']}・これから {counts['todo']}"
            f"（うち素材待ち {progress.waiting_count()}））"
        ),
        "columns": ["部", "章", "題", "状態", "試行", "最後の結果"],
        "rows": [
            [
                chapter.part_id,
                chapter.id,
                chapter.title,
                chapter.status_label,
                chapter.attempts,
                row_note(chapter)[:160],
            ]
            for chapter in progress.chapters
        ],
    }


def row_note(chapter: ChapterProgress) -> str:
    if chapter.status == "todo" and chapter.waiting_for:
        return "素材待ち：" + "、".join(chapter.waiting_for)
    return chapter.note


def register(registry: Registry) -> None:
    for function in (
        load_design,
        pick_chapter,
        record_passed,
        record_failed,
        summarize,
        prepare_round,
        prepare_review,
        gate,
        mark_invalid,
    ):
        registry.function()(function)
    for name in ("writer", "content", "citation"):
        registry.function(f"{name}_error")(error_streak)
    registry.condition()(rounds_left)
