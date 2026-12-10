"""実行フェーズの関数ノード（決まった手順。エージェントは使わない）。

進み具合と台帳を書き換えるのはここだけにする。
"""

from pathlib import Path
from typing import Any

from textbook_creator.application.agents import MAX_ATTEMPTS, ROUNDS_PER_ATTEMPT
from textbook_creator.application.assets import missing_assets
from textbook_creator.application.checks import machine_check
from textbook_creator.application.reports import WriterReport
from textbook_creator.application.retries import error_streak
from textbook_creator.application.services import BookServices, services_of
from textbook_creator.application.site.rebuild import rebuild_site
from textbook_creator.application.versioning import chapter_message, record_version
from textbook_creator.common.files import digest, file_stamps, read_json
from textbook_creator.domain.book import STATUS_LABELS, ChapterProgress, Progress, new_cover
from textbook_creator.domain.design import cover_plan
from textbook_creator.domain.layout import COVER_ID, BookPaths
from textbook_creator.domain.ledger import initial_entries
from textbook_creator.domain.ports import ChapterRoundsRepository, ProgressRepository
from textbook_creator.workflow import NodeContext, NodeResult, Registry

VIOLATION_NOTE = "役割の取り決め違反で無効（執筆が判定や設計書を、または検査役が原稿を書き換えた）"


def paths_of(node_context: NodeContext) -> BookPaths:
    return BookPaths(node_context.project_root)


def store_of(node_context: NodeContext) -> ProgressRepository:
    return services_of(node_context).progress


def rounds_of(node_context: NodeContext) -> ChapterRoundsRepository:
    return services_of(node_context).chapter_rounds


IMPORTED_COVER_NOTE = (
    "既にあった表紙の本文を使う（書き直すなら、修正項目の「章を書き直す」で表紙を選ぶ）"
)


def imported_cover(paths: BookPaths) -> bool:
    """表紙の本文が、この道具の試行を通らずに置かれているか（取り込んだ本。#80）。"""
    rounds = paths.rounds_dir(COVER_ID)
    # 設計書が変わって書き直すとき、前の周の記録は index@<バージョン> によける（set_aside_rounds）
    tried = rounds.exists() or any(rounds.parent.glob(f"{COVER_ID}@*"))
    return paths.draft_path(COVER_ID).exists() and not tried


def build_cover(
    design: dict[str, Any], old: ChapterProgress | None, imported: bool
) -> ChapterProgress:
    """表紙の本文の進み具合（#80）。表紙の設計の印が変わらなければ状態を残す。

    取り込んだ表紙の本文（試行を通っていないもの）は書き直さず、合格として扱う。
    """
    plan_digest = digest(cover_plan(design["outline"]))
    if old is not None and old.plan_digest == plan_digest:
        return old
    if imported:
        return new_cover(plan_digest).model_copy(
            update={"status": "passed", "note": IMPORTED_COVER_NOTE}
        )
    return new_cover(plan_digest)


def build_progress(
    design: dict[str, Any], version_name: str, old: Progress | None, imported: bool = False
) -> Progress:
    """設計書から進み具合を作る。前の進み具合で、中身の変わらない章は状態をそのまま残す。

    imported は、取り込んだ表紙の本文があるか（あれば表紙は書かない。#80）。
    """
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
    cover = build_cover(design, old.cover if old else None, imported)
    return Progress(design_version=version_name, chapters=chapters, cover=cover)


def load_design(node_context: NodeContext) -> NodeResult:
    services = services_of(node_context)
    paths = paths_of(node_context)
    design = services.plan.latest_design()
    requirements = services.intake.latest()
    if design is None or requirements is None:
        return NodeResult("missing", note="確定した設計書がない（先に計画を動かす）")
    version_name = f"v{design['version']:03d}"
    store = store_of(node_context)
    # 進み具合を読んでから書くまで、ほかの書き手と同じロックで囲む
    with services.lock.hold():
        old = store.progress()
        progress = build_progress(design, version_name, old, imported_cover(paths))
        if old is not None:
            kept = {chapter.id for chapter in progress.chapters if chapter.attempts}
            kept |= {COVER_ID} if progress.cover.attempts else set()
            for chapter in [*old.chapters, old.cover]:
                if chapter.id not in kept and chapter.attempts:
                    services.chapter_rounds.set_aside_rounds(chapter.id, old.design_version)
        store.save_progress(progress)
    ledger = services.ledger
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
            f"これから {counts['todo']}）。表紙の本文：{progress.cover.status_label}"
        ),
    )


def refresh_waiting(services: BookServices, progress: Progress) -> list[str]:
    """これからの章ごとに、まだ置かれていない素材を見直す。素材待ちになった章を返す。"""
    paths = services.paths
    design = services.plan.latest_design()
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
    services = services_of(node_context)
    # 進み具合を読んでから書くまで、ほかの書き手と同じロックで囲む
    with services.lock.hold():
        progress = store.progress()
        if progress is None:
            return NodeResult("none_left", note="これからの章はない")
        waiting = refresh_waiting(services, progress)
        store.save_progress(progress)
    chapter = progress.next_todo()
    waiting_text = f"（素材待ちで後回し：{'、'.join(waiting)}）" if waiting else ""
    if chapter is None and progress.chapters_settled() and progress.cover.status == "todo":
        chapter = progress.cover  # 全章が合格か要確認になったら、表紙の本文を書く（#80）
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
    data = rounds_of(node_context).round_file(
        context["chapter_id"], int(context["attempt"]), int(context["round"]), "writer"
    )
    return WriterReport.model_validate(data) if data else None


def refresh_index(node_context: NodeContext) -> None:
    """ページと CSS を作り直す。CSS を作れなくても、次の章の検査が理由を出すので止めない。"""
    rebuild_site(services_of(node_context))


def record_passed(node_context: NodeContext) -> NodeResult:
    """合格を記録し、最後の周の台帳の候補を台帳に入れる（矛盾したものは入れずに残す）。"""
    chapter_id = node_context.context["chapter_id"]
    store = store_of(node_context)
    services = services_of(node_context)
    # 進み具合を読んでから書くまで、ほかの書き手と同じロックで囲む
    with services.lock.hold():
        progress = store.progress()
        assert progress is not None
        chapter = progress.find(chapter_id)
        chapter.status = "passed"
        chapter.attempts += 1
        chapter.note = "機械の検査と 2 つの検査役に合格（人はまだ読んでいない）"
        report = last_writer_report(node_context)
        added, conflicts = services.ledger.merge(
            chapter_id, report.ledger_candidates if report else []
        )
        if conflicts:
            chapter.note += f"。台帳と矛盾した候補 {len(conflicts)} 件（write/conflicts.md）"
        store.save_progress(progress)
    refresh_index(node_context)
    record_version(
        services,
        chapter_message(chapter_id, chapter.title, chapter.status_label, chapter.attempts),
    )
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
    services = services_of(node_context)
    # 進み具合を読んでから書くまで、ほかの書き手と同じロックで囲む
    with services.lock.hold():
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
    status_label = chapter.status_label if chapter.status != "todo" else "不合格"
    record_version(
        services, chapter_message(chapter_id, chapter.title, status_label, chapter.attempts)
    )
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
    cover = progress.cover
    note += f"。表紙の本文：{cover.status_label}"
    if counts["needs_human"] or waiting or cover.status != "passed":
        return NodeResult("some_set_aside", note=note)
    return NodeResult("all_passed", note=note)


def prepare_round(node_context: NodeContext) -> NodeResult:
    """周を 1 進め、書く前の原稿を写す（再検査の差分の元）。"""
    context = node_context.context
    round_number = int(context.get("round", 0)) + 1
    rounds_of(node_context).snapshot(context["chapter_id"], int(context["attempt"]), round_number)
    return NodeResult(
        "ready", updates={"round": round_number, "error_streak": 0}, note=f"{round_number} 周目"
    )


def materials_digest(node_context: NodeContext, chapter_id: str) -> str:
    return digest(file_stamps(services_of(node_context).files.chapter_materials(chapter_id)))


def run_machine_check(node_context: NodeContext) -> list[str]:
    return machine_check(services_of(node_context), node_context.context["chapter_id"])


def prepare_review(node_context: NodeContext) -> NodeResult:
    """書く役の変更の差分を作り（再検査の範囲）、ページと図を書き出す（検査役が見る）。"""
    context = node_context.context
    chapter_id = context["chapter_id"]
    _, summary = rounds_of(node_context).write_diff(
        chapter_id, int(context["attempt"]), int(context["round"])
    )
    problems = run_machine_check(node_context)
    return NodeResult(
        "ready",
        updates={"materials_digest": materials_digest(node_context, chapter_id)},
        attributes={"book.check.problems": len(problems)},
        note=f"{summary}。機械の検査：{'問題なし' if not problems else f'{len(problems)} 件'}",
    )


# ---- コードの検証（#68） ----

# 章のコードのフォルダの中で、確かめる対象にしないもの（執筆役の「未実行」のメモ）
NOT_CODE = ("RUN_LOG.md",)


def code_files(paths: BookPaths, chapter_id: str) -> list[str]:
    """章のコード（本のフォルダからの相対パス、名前順）。検証役が全部を確かめる。"""
    folder = paths.code_dir / chapter_id
    if not folder.exists():
        return []
    return sorted(
        path.relative_to(paths.root).as_posix()
        for path in folder.rglob("*")
        if path.is_file()
        and path.name not in NOT_CODE
        and not any(part.startswith(".") or part == "__pycache__" for part in path.parts)
    )


def verify_enabled(paths: BookPaths) -> bool:
    """この本でコードを検証するか（book.json の verify_code。既定は切）。"""
    return bool((read_json(paths.meta_path) or {}).get("verify_code", False))


def verify_data_domains(paths: BookPaths) -> list[str]:
    """この本で検証役が取りに行ってよいデータの置き場（book.json の verify_domains。#91）。"""
    domains = (read_json(paths.meta_path) or {}).get("verify_domains", [])
    return [str(domain) for domain in domains] if isinstance(domains, list) else []


def plan_verify(node_context: NodeContext) -> NodeResult:
    """検証が入っていて、章にコードがあるときだけ、検証役を動かす。"""
    paths = paths_of(node_context)
    chapter_id = node_context.context["chapter_id"]
    files = code_files(paths, chapter_id) if verify_enabled(paths) else []
    if not files:
        return NodeResult("skip", updates={"verify_planned": False}, note="コードの検証はしない")
    return NodeResult(
        "verify",
        updates={"verify_planned": True},
        note=f"コード {len(files)} 個を動かして確かめる",
    )


def verify_problems(
    report: dict[str, Any] | None, files: list[str], root: Path | None = None
) -> list[str]:
    """関門で見ること：記録があり、すべての章のコードを確かめ、どのコマンドも終了コード 0。

    root を渡すと、どのコマンドも出力を verify/ の下のファイルに残したかも見る（執筆の役が
    そこから値を書き写すため。#91）。
    """
    if report is None:
        return ["コードの検証の記録がない"]
    problems = [
        f"コードの検証：{run['command']} が終了コード {run['exit_code']}（{run['summary']}）"
        for run in report.get("runs", [])
        if int(run.get("exit_code", 1)) != 0
    ]
    if root is not None:
        problems += [
            f"コードの検証：{run['command']} の出力が verify/ の下に保存されていない"
            for run in report.get("runs", [])
            if not saved_log(root, run.get("log", ""))
        ]
    covered = {file for run in report.get("runs", []) for file in run.get("files", [])}
    covered |= {entry["file"] for entry in report.get("not_executable", [])}
    missing = [file for file in files if file not in covered]
    if missing:
        problems.append(f"コードの検証：動かしていないコード：{'、'.join(missing)}")
    problems += [
        f"コードの検証：{problem['file']}（{problem['location']}）：{problem['problem']}"
        for problem in report.get("problems", [])
    ]
    return problems


def saved_log(root: Path, log: str) -> bool:
    """出力のファイルが verify/ の下にあるか。"""
    if not log:
        return False
    verify_dir = BookPaths(root).verify_dir.resolve()
    target = (root / log).resolve()
    return target.is_relative_to(verify_dir) and target.is_file()


def gate(node_context: NodeContext) -> NodeResult:
    """合否を決める：機械の検査、2 つの検査役の判定、検査のあとに原稿が変わっていないか。"""
    context = node_context.context
    chapter_id, attempt, round_number = (
        context["chapter_id"],
        int(context["attempt"]),
        int(context["round"]),
    )
    rounds = rounds_of(node_context)
    problems = run_machine_check(node_context)
    for name, label in (("content", "内容の検査"), ("citations", "出典の検査")):
        review = rounds.round_file(chapter_id, attempt, round_number, name)
        if review is None:
            problems.append(f"{label}の判定がない")
        elif not review.get("passed"):
            problems.append(f"{label}が合格にしていない（誤り {len(review.get('errors', []))} 件）")
    if context.get("verify_planned"):
        problems += verify_problems(
            rounds.round_file(chapter_id, attempt, round_number, "verify"),
            code_files(paths_of(node_context), chapter_id),
            node_context.project_root,
        )
    if materials_digest(node_context, chapter_id) != context.get("materials_digest"):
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


def rounds_left(context: dict[str, Any]) -> bool:
    return int(context.get("round", 0)) < ROUNDS_PER_ATTEMPT


def domain_view(services: BookServices) -> dict[str, Any] | None:
    """実行フェーズの状態の表。進み具合がなければ None。"""
    progress = services.progress.progress()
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
        plan_verify,
    ):
        registry.function()(function)
    for name in ("writer", "content", "citation", "verify"):
        registry.function(f"{name}_error")(error_streak)
    registry.condition()(rounds_left)
