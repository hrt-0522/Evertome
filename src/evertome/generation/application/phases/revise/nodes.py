"""直すループの関数のノード（決まった手順なので、プログラムで行う）。

revise（修正）：修正項目を読む → 振り分ける束を選ぶ → 振り分け役 → 次の束 …
  → 次の項目 → 項目の試行（子グラフ revision）→ 直した・直らなかったを記録 → 次の項目 …
revision（項目の試行）：周を始める → 直す → 差分と書き出し → 内容の検査 → 出典の検査 → 関門
  → 不合格で周が残っていれば、周を始めるに戻る

関門の機械の検査は、直す前からあった問題では落とさない（その項目の範囲ではないため）。
直しで新しく出た問題と、機械の検査から来た項目ならその誤りが残っていることで落とす。
上限まで直らなかった項目は要確認にし、原稿を直す前に戻す（確かめていない直しを残さない）。
直した項目の直す役が挙げた決めごとは、台帳の候補として足す（人が承認するまで使わない）。
"""

import shutil
from typing import Any

from evertome.common.files import digest, file_stamps, read_json, write_json_atomic
from evertome.generation.application import review_returns as returns
from evertome.generation.application.agents import MAX_ATTEMPTS
from evertome.generation.application.checks import page_problems
from evertome.generation.application.ledger import triage_candidates
from evertome.generation.application.reports import WriterReport
from evertome.generation.application.retries import NO_FAILURE, error_streak, failure, failure_of
from evertome.generation.application.revisions import (
    check_candidates,
    import_check_candidates,
    release_held_items,
)
from evertome.generation.application.services import BookServices, paths_of, services_of
from evertome.generation.application.site import quality
from evertome.generation.application.site.rebuild import rebuild_site
from evertome.generation.application.versioning import record_version, revision_message
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.node_notes import Note, checked, note, noted, put_note, text_of
from evertome.generation.domain.ports import BookFiles, RoundsRepository
from evertome.generation.domain.revisions import HELD_NOTE, RevisionItem
from evertome.workflow import NodeContext, NodeResult, Registry

VIOLATION = note("revise_violation")


BASELINE_FILE = "baseline.json"


def item_of(node_context: NodeContext) -> RevisionItem:
    return services_of(node_context).revisions.find(node_context.context["revision_id"])


def rounds_of(node_context: NodeContext) -> RoundsRepository:
    return services_of(node_context).revision_rounds(list(node_context.context["pages"]))


def materials_digest(node_context: NodeContext) -> str:
    files = services_of(node_context).files
    return digest(file_stamps(files.page_materials(node_context.context["pages"])))


def load_revisions(node_context: NodeContext) -> NodeResult:
    services = services_of(node_context)
    design = services.plan.latest_design()
    requirements = services.intake.latest()
    if design is None or requirements is None:
        return NodeResult("missing", **noted("revise_no_design"))
    store = services.revisions
    released = store.release_stale_fixing()
    # 機械の検査を取り込み直す：新しい誤りは採用で足し、もう出てこないものは見送りにする
    release_held_items(services)
    before = {item.id: item.status for item in store.items()}
    added = import_check_candidates(services)
    gone = [
        item.id
        for item in store.items()
        if item.status == "declined" and before.get(item.id) not in (None, "declined")
    ]
    counts = store.counts()
    said = noted(
        "revise_loaded",
        accepted=counts["accepted"],
        needs_human=counts["needs_human"],
        checks=note("revise_loaded_checks", added=len(added), gone=len(gone))
        if added or gone
        else "",
        released=note("revise_loaded_released", count=len(released)) if released else "",
    )
    return NodeResult(
        "ready",
        updates={
            "requirements": requirements,
            "design_version": f"v{design['version']:03d}",
            "error_streak": 0,
        },
        **said,
    )


JUDGE_BATCH_SIZE = 12  # 1 セッションで振り分ける修正項目の数（1 件ずつ原稿を開いて確かめるため）


def pick_judge_batch(node_context: NodeContext) -> NodeResult:
    """振り分け役がまだ見ていない候補（読者と仕上げから届いたもの）を、古い順に束で選ぶ。"""
    unjudged = services_of(node_context).revisions.unjudged()
    if not unjudged:
        return NodeResult("none_left", **noted("revise_none_to_judge"))
    batch = sorted(unjudged, key=lambda item: item.id)[:JUDGE_BATCH_SIZE]
    return NodeResult(
        "found",
        updates={"judge_ids": [item.id for item in batch], "error_streak": 0},
        **noted(
            "revise_judge_batch",
            count=len(batch),
            left=len(unjudged),
            items=[item.id for item in batch],
        ),
    )


def skip_judging(node_context: NodeContext) -> NodeResult:
    """振り分け役が続けて失敗した・取り決めに違反した。この実行では振り分けず、採用した項目を直す。"""
    return NodeResult("skipped", **noted("revise_judging_skipped"))


def pick_revision(node_context: NodeContext) -> NodeResult:
    store = services_of(node_context).revisions
    services = services_of(node_context)
    progress = services.progress.progress()
    design = services.plan.latest_design() or {}
    # 保留章の再執筆を先に行う。先に仕上げ由来の部分修正を当てると、
    # 査読時の原稿との一致を検証できなくなる。
    held = returns.held_pages(services)
    if any(i.source == "check" and i.status == "accepted" for i in store.items()):
        store.decline_stale_checks(
            {(tuple(pages), problem) for pages, problem, _, _ in check_candidates(services)}
        )
    accepted = [i for i in store.items() if i.status == "accepted"]
    accepted.sort(
        key=lambda i: (
            not (i.kind == "rewrite" and i.source == "check" and held.intersection(i.pages)),
            i.id,
        )
    )
    for item in accepted:
        if (
            not progress
            or item.source in ("human", "chat")
            or not any(
                ch.id in item.pages and returns.protected(services, ch, design)
                for ch in progress.pages()
            )
        ):
            break
        store.start_fixing(item.id)
        store.finish(item.id, False, HELD_NOTE, 1)
    else:
        return NodeResult("none_left", **noted("revise_none_accepted"))
    if item.kind == "rewrite":
        return start_rewrite(node_context, item)
    item = store.start_fixing(item.id)
    return NodeResult(
        "found",
        updates={
            "revision_id": item.id,
            "pages": item.pages,
            "chapter_id": item.id,  # 周の記録の置き場所の名前（revise/rounds/<項目>/）
            "attempt": item.attempts + 1,
            "round": 0,
            "gate_problems": [],
            "review_issues": [],
            **NO_FAILURE,
            "error_streak": 0,
        },
        **noted("revise_picked", item=item.id, pages=item.pages, problem=item.problem[:80]),
    )


def start_rewrite(node_context: NodeContext, item: RevisionItem) -> NodeResult:
    """章を書き直す項目：実行フェーズの章の試行を、その章の次の試行として始める。

    前の試行が合格しなかった項目は、章を戻さずに残した原稿と指摘から続ける（#115）。
    """
    services = services_of(node_context)
    chapter_id = item.pages[0]
    progress = services.progress.progress()
    attempts = progress.find(chapter_id).attempts if progress else 0
    continues = item.rewrite_base_attempt is not None
    item = services.revisions.start_fixing(item.id, rewrite_attempt=attempts + 1)
    reason = item.problem + (f"（どう直してほしいか：{item.request}）" if item.request else "")
    return NodeResult(
        "rewrite",
        updates={
            "revision_id": item.id,
            "pages": item.pages,
            "chapter_id": chapter_id,  # 周の記録は実行フェーズと同じ write/rounds/<章>/
            "attempt": attempts + 1,
            "round": 0,
            "gate_problems": [],
            "review_issues": [],
            **NO_FAILURE,
            "error_streak": 0,
            "rewrite_reason": f"修正項目 {item.id}：{reason}",
            "rewrite_continues": continues,
        },
        **noted(
            "revise_rewrite_continue" if continues else "revise_rewrite",
            item=item.id,
            chapter=chapter_id,
            problem=item.problem[:80],
        ),
    )


def record_rewritten(node_context: NodeContext) -> NodeResult:
    """章を書き直して合格した：章を合格にし、台帳の候補を入れ、項目を直したにする。"""
    services = services_of(node_context)
    context = node_context.context
    chapter_id, attempt = context["chapter_id"], int(context["attempt"])
    item_id = context["revision_id"]
    data = services.chapter_rounds.round_file(chapter_id, attempt, int(context["round"]), "writer")
    candidates = WriterReport.model_validate(data).ledger_candidates if data else []
    with services.lock.hold():
        progress = services.progress.progress()
        assert progress is not None
        chapter = progress.find(chapter_id)
        chapter.status = "passed"
        chapter.review_return = {}
        chapter.attempts = attempt
        put_note(chapter, note("chapter_rewritten", item=item_id))
        services.progress.save_progress(progress)
    added, conflicts = services.ledger.merge(f"修正 {item_id}", candidates, status="candidate")
    item = services.revisions.finish(
        item_id, True, "書き直して、機械の検査と 2 つの検査役に合格", 1
    )
    ledger = ledger_note(services, added, conflicts)
    rebuild_pages(services)
    record_version(services, revision_message(item.id, item.problem, f"{chapter_id} を書き直した"))
    return NodeResult(
        "recorded",
        **noted("revise_rewritten", item=item_id, chapter=chapter_id, ledger=ledger),
    )


def ledger_note(services: BookServices, added: list, conflicts: list) -> "Note | str":
    """台帳の候補が増えたら振り分けて、承認した決めごとに反する言い方を修正項目に足す。"""
    if not (added or conflicts):
        return ""
    triage = triage_candidates(services)
    new_items = import_check_candidates(services)
    return note(
        "revise_ledger",
        added=len(added),
        conflicts=len(conflicts),
        triage=triage.note(),
        items=len(new_items),
    )


def record_unrewritten(node_context: NodeContext) -> NodeResult:
    """章の書き直しがこの試行で合格しなかった（章の状態は変えない）。

    試行が残っていれば、原稿はそのままにして次の試行で続ける（#115）。上限に達して要確認に
    なったら、この項目で最初に書き直す前の章に戻す。
    """
    services = services_of(node_context)
    context = node_context.context
    chapter_id, attempt = context["chapter_id"], int(context["attempt"])
    reason = (
        "；".join(context.get("gate_problems", []))
        if context.get("review_issues")
        else failure_of(context) or "；".join(context.get("gate_problems", [])[:3])
    )
    base_attempt = services.revisions.find(context["revision_id"]).rewrite_base_attempt
    with services.lock.hold():
        progress = services.progress.progress()
        assert progress is not None
        ch = progress.find(chapter_id)
        if ch.review_return and context.get("materials_digest"):
            ch.review_return["materials"] = context["materials_digest"]
        ch.attempts = attempt  # 次の試行の記録を別の置き場にする
        services.progress.save_progress(progress)
    item = services.revisions.finish(
        context["revision_id"],
        False,
        text_of(reason) or "書き直せなかった",
        1 if quality.blocked(context) else MAX_ATTEMPTS,
    )
    if item.status == "accepted":
        outcome = f"{chapter_id} の書き直しを次の試行で続ける"
        record_version(services, revision_message(item.id, item.problem, outcome))
        return NodeResult(
            "recorded",
            **noted("revise_rewrite_next", item=item.id, chapter=chapter_id, reason=short(reason)),
        )
    restore_chapter(services.paths, services.files, chapter_id, base_attempt or attempt)
    returns.follow_materials(services, [chapter_id])
    returns.recover_revision(services, context)
    rebuild_pages(services)
    record_version(
        services,
        revision_message(item.id, item.problem, f"{item.status_label}（{chapter_id} は戻した）"),
    )
    return NodeResult(
        "recorded",
        **noted(
            "revise_rewrite_reverted", item=item.id, item_status=item.status, chapter=chapter_id
        ),
    )


def short(reason: "Note | str") -> "Note | str":
    """メモに入れる理由（検査の指摘の文は 160 文字まで）。"""
    return reason if isinstance(reason, Note) else reason[:160]


def restore_chapter(paths: BookPaths, files: BookFiles, chapter_id: str, attempt: int) -> None:
    """章の材料（原稿・図・コード）を、試行の 1 周目の前の写しに戻す。"""
    before_dir = paths.rounds_dir(chapter_id) / f"{attempt}-1" / "before"
    if not before_dir.exists():
        return
    originals = {
        path.relative_to(before_dir): path for path in before_dir.rglob("*") if path.is_file()
    }
    for current in files.chapter_materials(chapter_id):
        for file in [current] if current.is_file() else current.rglob("*"):
            if file.is_file() and file.relative_to(paths.root) not in originals:
                file.unlink()  # 書き直しで増えたファイル
    for relative, original in originals.items():
        target = paths.root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, target)


def rebuild_pages(services: BookServices) -> None:
    """ページと CSS を作り直す。CSS を作れなくても、修正の検査が理由を出すので止めない。"""
    rebuild_site(services)


def restore_original(paths: BookPaths, files: BookFiles, item_id: str, pages: list[str]) -> None:
    """直す前の写し（1 回目の試行の 1 周目）に、直すページを戻す。"""
    before_dir = paths.revision_rounds_dir(item_id) / "1-1" / "before"
    if not before_dir.exists():
        return
    originals = {
        path.relative_to(before_dir): path for path in before_dir.rglob("*") if path.is_file()
    }
    for current in files.page_materials(pages):
        relative = current.relative_to(paths.root)
        if relative not in originals:
            current.unlink()  # 直しで増えたファイル
    for relative, original in originals.items():
        target = paths.root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, target)


def record_fixed(node_context: NodeContext) -> NodeResult:
    services = services_of(node_context)
    context = node_context.context
    item = services.revisions.finish(
        context["revision_id"], True, "機械の検査と 2 つの検査役に合格", MAX_ATTEMPTS
    )
    returns.follow_materials(services, item.pages)
    data = rounds_of(node_context).round_file(
        item.id, int(context["attempt"]), int(context["round"]), "fixer"
    )
    candidates = WriterReport.model_validate(data).ledger_candidates if data else []
    added, conflicts = services.ledger.merge(f"修正 {item.id}", candidates, status="candidate")
    # 振り分けて、承認した決めごとに反する言い方があれば直す項目を足す（このループが続けて直す）
    ledger = ledger_note(services, added, conflicts)
    record_version(services, revision_message(item.id, item.problem, "直した"))
    return NodeResult("recorded", **noted("revise_fixed", item=item.id, ledger=ledger))


def record_unfixed(node_context: NodeContext) -> NodeResult:
    services = services_of(node_context)
    context = node_context.context
    paths = paths_of(node_context)
    reason = (
        "；".join(context.get("gate_problems", []))
        if context.get("review_issues")
        else failure_of(context) or "；".join(context.get("gate_problems", [])[:3])
    )
    item = services.revisions.finish(
        context["revision_id"],
        False,
        text_of(reason) or "直らなかった",
        1 if quality.blocked(context) else MAX_ATTEMPTS,
    )
    if item.status == "needs_human":
        restore_original(paths, services.files, item.id, item.pages)
        returns.recover_revision(services, context)
        rebuild_pages(services)
    outcome = item.status_label if item.status == "needs_human" else "直らなかった（もう一度直す）"
    record_version(services, revision_message(item.id, item.problem, outcome))
    return NodeResult(
        "recorded",
        **noted("revise_unfixed", item=item.id, item_status=item.status, reason=short(reason)),
    )


def summarize_revisions(node_context: NodeContext) -> NodeResult:
    counts = services_of(node_context).revisions.counts()
    said = noted("revise_summary", fixed=counts["fixed"], needs_human=counts["needs_human"])
    return NodeResult("some_set_aside" if counts["needs_human"] else "all_fixed", **said)


def prepare_revision_round(node_context: NodeContext) -> NodeResult:
    """周を 1 進め、直す前の原稿を写す。項目の最初の周では、直す前の機械の検査も残す。"""
    context = node_context.context
    round_number = int(context.get("round", 0)) + 1
    attempt = int(context["attempt"])
    rounds = rounds_of(node_context)
    rounds.snapshot(context["revision_id"], attempt, round_number)
    baseline_path = (
        paths_of(node_context).revision_rounds_dir(context["revision_id"]) / BASELINE_FILE
    )
    if not baseline_path.exists():
        write_json_atomic(
            baseline_path, {"problems": page_problems(services_of(node_context), context["pages"])}
        )
    return NodeResult(
        "ready",
        updates={"round": round_number, "error_streak": 0},
        **noted("round", round=round_number),
    )


def prepare_revision_review(node_context: NodeContext) -> NodeResult:
    """差分を作り、ページを書き出す（検査役が見る）。"""
    context = node_context.context
    _, summary = rounds_of(node_context).write_diff(
        context["revision_id"], int(context["attempt"]), int(context["round"])
    )
    problems = page_problems(services_of(node_context), context["pages"])
    return NodeResult(
        "ready",
        updates={
            "measurements": quality.measurements(
                paths_of(node_context),
                context["pages"],
                services_of(node_context).plan.latest_design() or {},
            ),
            "materials_digest": materials_digest(node_context),
        },
        attributes={"book.check.problems": len(problems)},
        **checked(summary, problems).result(),
    )


def new_problems(node_context: NodeContext) -> list[str]:
    """直しで新しく出た機械の検査の問題（直す前からあったものは除く）。"""
    context = node_context.context
    baseline_path = (
        paths_of(node_context).revision_rounds_dir(context["revision_id"]) / BASELINE_FILE
    )
    baseline = set((read_json(baseline_path) or {}).get("problems", []))
    current = page_problems(services_of(node_context), context["pages"])
    return [
        problem
        for problem in current
        if problem not in baseline or returns.owner(problem) != "writer"
    ]


def check_item_remains(node_context: NodeContext) -> list[str]:
    """機械の検査から来た項目なら、その誤りが消えたか。"""
    item = item_of(node_context)
    if item.source != "check":
        return []
    remaining = {
        (tuple(pages), problem)
        for pages, problem, _, _ in check_candidates(services_of(node_context), pending_review=True)
    }
    if (tuple(item.pages), item.problem) in remaining:
        return [f"修正項目の誤りが、機械の検査にまだ出ている：{item.problem}"]
    return []


def revision_gate(node_context: NodeContext) -> NodeResult:
    """合否を決める。

    直しで新しく出た問題がない、項目の誤りが消えた、2 つの検査役の合格、検査のあと変わっていない。
    """
    context = node_context.context
    attempt, round_number = int(context["attempt"]), int(context["round"])
    rounds = rounds_of(node_context)
    issues = [e for e in context.get("review_issues", []) if e["owner"] == "assembly"]
    problems = new_problems(node_context) + check_item_remains(node_context)
    issues.extend(returns.machine_findings(problems))
    for name, label in (("content", "内容の検査"), ("citations", "出典の検査")):
        review = rounds.round_file(context["revision_id"], attempt, round_number, name)
        if review is None:
            problems.append(f"{label}の判定がない")
        elif not review.get("passed"):
            issues.extend(returns.findings(review, name))
            if not review.get("item_resolved", False):
                problems.append(
                    f"{label}：修正項目がまだ直っていない（{review.get('item_note', '')}）"
                )
            if review.get("errors"):
                problems.append(f"{label}：直しで入った誤り {len(review['errors'])} 件")
    problems[:0] = [returns.describe(e) for e in issues]
    if materials_digest(node_context) != context.get("materials_digest"):
        problems.append("検査のあとに原稿・図・コードが変わった（再検査が要る）")
    if reports := context.get("measurements"):
        evidence = quality.assess(
            paths_of(node_context),
            services_of(node_context).plan.latest_design() or {},
            reports,
            rounds.round_file(context["revision_id"], attempt, round_number, "content") or {},
            rounds.round_file(context["revision_id"], attempt, round_number, "citations") or {},
            problems,
            node_context.run_id,
            attempt,
            round_number,
            context["revision_id"],
        )
        rounds.save_round_file(context["revision_id"], attempt, round_number, "quality", evidence)
    if not problems:
        return NodeResult("passed", updates={"gate_problems": []}, **noted("gate_passed"))
    return NodeResult(
        "failed",
        updates={
            "gate_problems": problems,
            "review_issues": issues,
            **NO_FAILURE,
            "failure_reason": "；".join(problems[:5]),
        },
        attributes={"book.gate.problems": len(problems)},
        **noted("gate_failed", problems="；".join(problems[:3])[:300]),
    )


def revision_mark_invalid(node_context: NodeContext) -> NodeResult:
    return NodeResult("set", updates=failure(VIOLATION), **VIOLATION.result())


def domain_view(services: BookServices) -> dict[str, Any] | None:
    """修正項目の表（画面の「本の状態」）。項目がなければ None。"""
    paths = services.paths
    if not paths.revision_items_path.exists():
        return None
    store = services.revisions
    counts = store.counts()
    return {
        "title": (
            f"修正項目（採用 {counts['accepted']}・直し中 {counts['fixing']}・"
            f"直した {counts['fixed']}・"
            f"要確認 {counts['needs_human']}）"
        ),
        "columns": ["項目", "状態", "ページ", "問題", "試行", "最後の経過"],
        "rows": [
            [
                item.id,
                item.status_label,
                "、".join(item.pages),
                item.problem[:120],
                item.attempts,
                (item.history[-1].note or item.history[-1].event)[:160] if item.history else "",
            ]
            for item in store.items()
            if item.status not in ("candidate", "declined")
        ],
    }


def register(registry: Registry) -> None:

    for function in (
        load_revisions,
        pick_judge_batch,
        skip_judging,
        pick_revision,
        record_rewritten,
        record_unrewritten,
        record_fixed,
        record_unfixed,
        summarize_revisions,
        prepare_revision_round,
        prepare_revision_review,
        revision_gate,
        revision_mark_invalid,
    ):
        registry.function()(function)
    for name in ("fixer", "revision_content", "revision_citation", "judge"):
        registry.function(f"{name}_error")(error_streak)
