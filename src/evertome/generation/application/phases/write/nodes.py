"""実行フェーズの関数ノード（決まった手順。エージェントは使わない）。

進み具合と台帳を書き換えるのはここだけにする。
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from evertome.common.files import digest, file_stamps
from evertome.generation.application import review_returns as returns
from evertome.generation.application.agents import MAX_ATTEMPTS, ROUNDS_PER_ATTEMPT
from evertome.generation.application.assets import missing_assets
from evertome.generation.application.chapter_code import RUN_LOG_NAME, chapter_code_files
from evertome.generation.application.checks import machine_check
from evertome.generation.application.phases.write import gate_records
from evertome.generation.application.phases.write.prompts import (
    citation_review_prompt,
    content_review_prompt,
    verify_prompt,
)
from evertome.generation.application.reports import WriterReport
from evertome.generation.application.retries import NO_FAILURE, error_streak, failure, failure_of
from evertome.generation.application.services import (
    BookServices,
    paths_of,
    services_of,
    settings_of,
)
from evertome.generation.application.site import listings, quality
from evertome.generation.application.site.lessons import check_position, practice_problems
from evertome.generation.application.site.rebuild import rebuild_site
from evertome.generation.application.versioning import chapter_message, record_version
from evertome.generation.domain.book import APPENDIX_PART, ChapterProgress, Progress, new_cover
from evertome.generation.domain.design import appendix_plan, cover_plan, practice_errors
from evertome.generation.domain.evidence import fingerprint
from evertome.generation.domain.layout import COVER_ID, BookPaths
from evertome.generation.domain.ledger import initial_entries
from evertome.generation.domain.node_notes import Note, checked, note, noted, put_note, text_of
from evertome.generation.domain.ports import ChapterRoundsRepository, ProgressRepository
from evertome.workflow import NodeContext, NodeResult, Registry

VIOLATION = note("write_violation")


def store_of(node_context: NodeContext) -> ProgressRepository:
    return services_of(node_context).progress


def rounds_of(node_context: NodeContext) -> ChapterRoundsRepository:
    return services_of(node_context).chapter_rounds


IMPORTED_COVER = note("chapter_imported_cover")


def imported(paths: BookPaths, page_id: str) -> bool:
    """表紙や付録の原稿が、この道具の試行を通らずに置かれているか（取り込んだ本。#80）。"""
    rounds = paths.rounds_dir(page_id)
    # 設計書が変わって書き直すとき、前の周の記録は index@<バージョン> によける（set_aside_rounds）
    tried = rounds.exists() or any(rounds.parent.glob(f"{page_id}@*"))
    return paths.draft_path(page_id).exists() and not tried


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
        cover = new_cover(plan_digest).model_copy(update={"status": "passed"})
        put_note(cover, IMPORTED_COVER)
        return cover
    return new_cover(plan_digest)


def build_appendices(
    design: dict[str, Any], old: Progress | None, written: Callable[[str], bool]
) -> list[ChapterProgress]:
    """付録の進み具合。設計の印が変わらなければ状態を残し、取り込んだ原稿は合格として扱う。"""
    previous = {page.id: page for page in old.appendices} if old else {}
    pages = []
    for item in design["outline"].get("appendices", []):
        plan_digest = digest(appendix_plan(item))
        kept = previous.get(item["id"])
        if kept and kept.plan_digest == plan_digest:
            pages.append(kept)
            continue
        page = ChapterProgress(
            id=item["id"], title=item["title"], part_id=APPENDIX_PART, plan_digest=plan_digest
        )
        if kept is None and written(page.id):
            page.status = "passed"
            put_note(page, note("chapter_imported_appendix"))
        pages.append(page)
    return pages


def build_progress(
    design: dict[str, Any],
    version_name: str,
    old: Progress | None,
    imported: bool = False,
    written: Callable[[str], bool] = lambda _: False,
) -> Progress:
    """設計書から進み具合を作る。前の進み具合で、中身の変わらない章は状態をそのまま残す。

    imported は、取り込んだ表紙の本文があるか（あれば表紙は書かない。#80）。
    written は、付録の原稿が道具の試行を通らずに置かれているか。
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
    return Progress(
        design_version=version_name,
        chapters=chapters,
        appendices=build_appendices(design, old, written),
        cover=cover,
    )


def load_design(node_context: NodeContext) -> NodeResult:
    services = services_of(node_context)
    paths = paths_of(node_context)
    design = services.plan.latest_design()
    requirements = services.intake.latest()
    if design is None or requirements is None:
        return NodeResult("missing", **noted("write_no_design"))
    version_name = f"v{design['version']:03d}"
    store = store_of(node_context)
    # 進み具合を読んでから書くまで、ほかの書き手と同じロックで囲む
    with services.lock.hold():
        old = store.progress()
        progress = build_progress(
            design,
            version_name,
            old,
            not services.source_problem and imported(paths, COVER_ID),
            lambda page: not services.source_problem and imported(paths, page),
        )
        if old is not None:
            for ch in progress.pages():
                prior = next((c for c in old.pages() if c.id == ch.id), None)
                if (
                    prior
                    and prior.review_return.get("state") == "approved"
                    and prior.review_return["design"] == fingerprint(design)
                ):
                    ch.review_return = prior.review_return
                    if not returns.unchanged(services, ch, design):
                        ch.status = "needs_human"
                        put_note(ch, note("plan_return_stale"))
                    elif old.design_version != version_name:
                        ch.status = "todo"
                        ch.attempts = 0
                        put_note(ch, "")
                elif prior:
                    returns.reopen(services, ch, design)
            kept = {page.id for page in progress.pages() if page.attempts}
            for chapter in old.pages():
                if chapter.id not in kept and chapter.attempts:
                    services.chapter_rounds.set_aside_rounds(chapter.id, old.design_version)
        # 確定済みの全体検査で必ず不合格になる設計は、執筆で再試行しない。
        if old and old.design_version != version_name:
            for chapter in progress.pages():
                if returns.awaiting_plan(chapter):
                    chapter.status = "todo"
                    put_note(chapter, "")
        for chapter in progress.chapters:
            if chapter.status == "todo" and (gaps := quality.gaps(design, chapter.id)):
                chapter.status = "needs_human"
                put_note(chapter, gaps[0])
                chapter.note_values["plan_hold"] = True
        if all(returns.awaiting_plan(chapter) for chapter in progress.chapters):
            for page in [*progress.appendices, progress.cover]:
                if page.status == "todo":
                    page.status = "needs_human"
                    put_note(page, progress.chapters[0].note)
                    page.note_values["plan_hold"] = True
        store.save_progress(progress)
    ledger = services.ledger
    if not paths.ledger_path.exists():
        ledger.save(initial_entries(design["outline"]))
    elif ledger.behind(design["outline"]):
        ledger.follow(design["outline"])
    counts = progress.counts()
    return NodeResult(
        "ready",
        updates={"requirements": requirements, "design_version": version_name, "error_streak": 0},
        attributes={"book.write.chapters": len(progress.chapters)},
        **noted(
            "write_design",
            version=version_name,
            chapters=len(progress.chapters),
            passed=counts["passed"],
            needs_human=counts["needs_human"],
            todo=counts["todo"],
            cover_status=status_word(progress.cover),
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
            return NodeResult("none_left", **noted("write_none_left", waiting=""))
        waiting = refresh_waiting(services, progress)
        store.save_progress(progress)
    chapter = progress.next_page()  # 全章のあとに付録、最後に表紙の本文を書く（#80）
    waiting_note = note("write_waiting", chapters=waiting) if waiting else ""
    if chapter is None:
        return NodeResult("none_left", **noted("write_none_left", waiting=waiting_note))
    return NodeResult(
        "found",
        updates={
            "chapter_id": chapter.id,
            "attempt": chapter.attempts + 1,
            "review_issues": [],
            "returned": chapter.review_return.get("issues", [])
            if chapter.review_return.get("state") == "approved"
            else [],
            "return_stamp": chapter.review_return.get("materials")
            if chapter.review_return.get("state") == "approved"
            else None,
            "round": 0,
            "gate_problems": [],
            **NO_FAILURE,
            "error_streak": 0,
        },
        **noted(
            "write_picked",
            chapter=chapter.id,
            title=chapter.title,
            attempt=chapter.attempts + 1,
            waiting=waiting_note,
        ),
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
    if services.source_problem and services.source_problem(chapter_id):
        raise ValueError("合格記録の前に根拠が変わりました。再検査してください")
    # 進み具合を読んでから書くまで、ほかの書き手と同じロックで囲む
    with services.lock.hold():
        progress = store.progress()
        assert progress is not None
        chapter = progress.find(chapter_id)
        chapter.status = "passed"
        returns.resolve_revision(services, chapter)
        chapter.review_return = {}
        chapter.attempts += 1
        report = last_writer_report(node_context)
        added, conflicts = services.ledger.merge(
            chapter_id, report.ledger_candidates if report else []
        )
        put_note(
            chapter,
            note("chapter_passed_conflicts", count=len(conflicts))
            if conflicts
            else note("chapter_passed"),
        )
        store.save_progress(progress)
    refresh_index(node_context)
    record_version(
        services,
        chapter_message(chapter_id, chapter.title, chapter.status_label, chapter.attempts),
    )
    return NodeResult(
        "recorded",
        attributes={"book.ledger.added": len(added), "book.ledger.conflicts": len(conflicts)},
        **noted("write_passed", chapter=chapter_id, added=len(added), conflicts=len(conflicts)),
    )


def finished_findings(node_context: NodeContext) -> list[dict[str, Any]]:
    """関門まで進まずに終わった周で、終わっていた検査の指摘。"""
    context = node_context.context
    place = context["chapter_id"], int(context["attempt"]), int(context.get("round", 0))
    return [
        finding
        for name in ("content", "citations")
        for finding in returns.findings(
            rounds_of(node_context).round_file(*place, name) or {}, name
        )
    ]


def record_failed(node_context: NodeContext) -> NodeResult:
    """不合格を記録する。試行の上限に達したら要確認にして脇に置く（ほかの章を進める）。"""
    context = node_context.context
    # 関門まで進んだ周は、関門が指摘を集めている。エラーで打ち切った周は、ここで集める
    stopped = text_of(failure_of(context)) if context.get("failure_note") else ""
    if stopped and (found := finished_findings(node_context)):
        context = {**context, "review_issues": found}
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
        reason = failure_of(context) or "；".join(problems[:5]) or note("chapter_failed")
        if context.get("review_issues"):
            reason = "；".join(
                [
                    *([stopped] if stopped else []),
                    *(returns.describe(e) for e in context["review_issues"]),
                    *(p for p in problems if not p.startswith(("【設計】", "【組立】"))),
                ]
            )
        put_note(chapter, reason)
        if quality.blocked(context) or chapter.attempts >= MAX_ATTEMPTS:
            chapter.status = "needs_human"
            returns.remember(services, chapter, context)
            chapter.review_return["run"] = node_context.run_id
            if not returns.allowed(chapter.review_return) and any(
                e["owner"] in ("outline", "detail") for e in chapter.review_return["issues"]
            ):
                put_note(chapter, note("plan_return_limit", reason=chapter.note))
        store.save_progress(progress)
    refresh_index(node_context)
    status_label = (
        chapter.status_label if chapter.status != "todo" else note("chapter_failed").text()
    )
    record_version(
        services, chapter_message(chapter_id, chapter.title, status_label, chapter.attempts)
    )
    return NodeResult(
        "recorded",
        **noted(
            "write_recorded_failed",
            chapter=chapter_id,
            chapter_status=chapter.status,
            reason=reason if isinstance(reason, Note) else reason[:200],
        ),
    )


def summarize(node_context: NodeContext) -> NodeResult:
    progress = store_of(node_context).progress()
    assert progress is not None
    refresh_index(node_context)
    counts = progress.counts()
    waiting = progress.waiting_count()
    cover = progress.cover
    said = noted(
        "write_summary",
        passed=counts["passed"],
        needs_human=counts["needs_human"],
        waiting=note("write_summary_waiting", count=waiting) if waiting else "",
        cover_status=status_word(cover),
    )
    if counts["needs_human"] or waiting or any(p.status != "passed" for p in progress.pages()):
        return NodeResult("some_set_aside", **said)
    return NodeResult("all_passed", **said)


def status_word(chapter: ChapterProgress) -> str:
    """章の状態の ID（素材を待っていれば waiting_assets）。メモの chapter_status に入れる。"""
    return "waiting_assets" if chapter.status == "todo" and chapter.waiting_for else chapter.status


def prepare_round(node_context: NodeContext) -> NodeResult:
    """周を 1 進め、書く前の原稿を写す（再検査の差分の元）。"""
    context = node_context.context
    round_number = int(context.get("round", 0)) + 1
    if context.get("return_stamp") and round_number == 1 and context["attempt"] == 1:
        services = services_of(node_context)
        progress = services.progress.progress()
        if not progress or not returns.unchanged(
            services, progress.find(context["chapter_id"]), services.plan.latest_design() or {}
        ):
            return NodeResult(
                "stale",
                updates={
                    "review_issues": context["returned"],
                    "gate_problems": [note("plan_return_stale").text()],
                    "materials_digest": context["return_stamp"],
                },
            )
    rounds_of(node_context).snapshot(context["chapter_id"], int(context["attempt"]), round_number)
    return NodeResult(
        "ready",
        updates={"round": round_number, "error_streak": 0},
        **noted("round", round=round_number),
    )


def materials_digest(node_context: NodeContext, chapter_id: str) -> str:
    return digest(file_stamps(services_of(node_context).files.chapter_materials(chapter_id)))


def run_machine_check(node_context: NodeContext) -> list[str]:
    return machine_check(
        services_of(node_context), node_context.context["chapter_id"], save_measurements=True
    )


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
        updates={
            "materials_digest": materials_digest(node_context, chapter_id),
            "measurements": quality.measurements(
                paths_of(node_context),
                [chapter_id],
                services_of(node_context).plan.latest_design() or {},
            ),
            "practice_errors": [e for e in problems if e.startswith("教材 ")],
        },
        attributes={"book.check.problems": len(problems)},
        **checked(summary, problems).result(),
    )


# ---- コードの検証（#68） ----


def code_files(paths: BookPaths, chapter_id: str) -> list[str]:
    """章のコード（本のフォルダからの相対パス、名前順）。検証役が全部を確かめる。

    付録に載せる一覧と同じ決まりで、確かめ方のメモ（RUN_LOG.md）だけを外す。
    """
    return [
        path.relative_to(paths.root).as_posix()
        for path in chapter_code_files(paths, chapter_id)
        if path.name != RUN_LOG_NAME
    ]


def plan_verify(node_context: NodeContext) -> NodeResult:
    """検証が入っていて、章にコードがあるときだけ、検証役を動かす。"""
    services = services_of(node_context)
    chapter_id = node_context.context["chapter_id"]
    files = code_files(services.paths, chapter_id) if settings_of(services).verify_code else []
    if not files:
        return NodeResult("skip", updates={"verify_planned": False}, **noted("write_no_verify"))
    return NodeResult(
        "verify",
        updates={"verify_planned": True},
        **noted("write_verify", count=len(files)),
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
    """合否を決める：機械の検査、2 つの検査役の判定、検査のあとに原稿が変わっていないか。

    判定は評価の記録（約束 3）としても出す（#337。gate_records.py）。
    """
    context = node_context.context
    chapter_id, attempt, round_number = (
        context["chapter_id"],
        int(context["attempt"]),
        int(context["round"]),
    )
    rounds = rounds_of(node_context)
    subject = gate_records.subject_of(node_context)
    machine = run_machine_check(node_context)
    material_errors = [item for item in machine if item.startswith("教材 ")]
    previous = rounds.latest_round_file(chapter_id, "practice") or {}
    if material_errors or previous.get("problems"):
        rounds.save_round_file(
            chapter_id,
            attempt,
            round_number,
            "practice",
            {
                "problems": material_errors,
                "resolved": [
                    item for item in previous.get("problems", []) if item not in material_errors
                ],
            },
        )
    content = rounds.round_file(chapter_id, attempt, round_number, "content") or {}
    remaining = returns.remaining_assembly(context, content)
    issues = list(remaining)
    problems = list(machine)
    issues.extend(returns.machine_findings(machine, chapter_id))
    validate = services_of(node_context).source_problem
    if validate and (reason := validate(chapter_id)):
        problems.append(reason)
    records = [
        gate_records.verdict(gate_records.MACHINE_CHECK, machine, GATE_VERSIONS["machine"], subject)
    ]
    for name, label, record_name in (
        ("content", "内容の検査", gate_records.CONTENT),
        ("citations", "出典の検査", gate_records.CITATIONS),
    ):
        review = rounds.round_file(chapter_id, attempt, round_number, name)
        records.append(
            gate_records.review_verdict(record_name, review, GATE_VERSIONS[name], subject)
        )
        if review is None:
            problems.append(f"{label}の判定がない")
        elif not review.get("passed"):
            issues.extend(returns.findings(review, name))
            problems.append(f"{label}が合格にしていない（誤り {len(review.get('errors', []))} 件）")
    for issue in issues:
        if issue["owner"] != "writer":
            problems.insert(0, returns.describe(issue))
    if context.get("verify_planned"):
        verify = verify_problems(
            rounds.round_file(chapter_id, attempt, round_number, "verify"),
            code_files(paths_of(node_context), chapter_id),
            node_context.project_root,
        )
        problems += verify
        records.append(
            gate_records.verdict(
                gate_records.CODE_VERIFICATION, verify, GATE_VERSIONS["verify"], subject
            )
        )
    if materials_digest(node_context, chapter_id) != context.get("materials_digest"):
        problems.append("検査のあとに原稿・図・コードが変わった（再検査が要る）")
    if reports := context.get("measurements"):
        evidence = quality.assess(
            paths_of(node_context),
            services_of(node_context).plan.latest_design() or {},
            reports,
            rounds.round_file(chapter_id, attempt, round_number, "content") or {},
            rounds.round_file(chapter_id, attempt, round_number, "citations") or {},
            problems,
            node_context.run_id,
            attempt,
            round_number,
        )
        rounds.save_round_file(chapter_id, attempt, round_number, "quality", evidence)
    records.append(
        gate_records.verdict(gate_records.CHAPTER_GATE, problems, GATE_VERSIONS["gate"], subject)
    )
    gate_records.emit(node_context, records)
    if not problems:
        return NodeResult("passed", updates={"gate_problems": []}, **noted("gate_passed"))
    return NodeResult(
        "failed",
        updates={
            "gate_problems": problems,
            "review_issues": issues,
            # 直ったと答えた【組立】は外す。次の周は直した所だけを見るので、もう答えない
            "returned": [
                e for e in context.get("returned", []) if e["owner"] != "assembly" or e in remaining
            ],
            **NO_FAILURE,
            "failure_reason": "；".join(problems[:5]),
        },
        attributes={"book.gate.problems": len(problems)},
        **noted("gate_failed", problems="；".join(problems[:3])[:300]),
    )


# 関門の採点役のバージョン（判定を左右する指示の文面と決まりの指紋。#337）
GATE_VERSIONS = {
    "machine": gate_records.fingerprint(
        run_machine_check,
        machine_check,
        practice_problems,
        check_position,
        practice_errors,
        quality.measure,
        quality.gaps,
        listings.expand,
        listings.verify,
        listings.validate,
    ),
    "content": gate_records.fingerprint(
        content_review_prompt, quality.instructions, quality.review_errors
    ),
    "citations": gate_records.fingerprint(citation_review_prompt),
    "verify": gate_records.fingerprint(verify_prompt, verify_problems, saved_log),
    "gate": gate_records.fingerprint(gate, verify_problems, saved_log, quality.assess),
}


def mark_invalid(node_context: NodeContext) -> NodeResult:
    return NodeResult("set", updates=failure(VIOLATION), **VIOLATION.result())


def rounds_left(context: dict[str, Any]) -> bool:
    owners = {e["owner"] for e in context.get("review_issues", [])}
    can_fix = not quality.blocked(context) or owners == {"assembly", "writer"}
    return can_fix and int(context.get("round", 0)) < ROUNDS_PER_ATTEMPT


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
