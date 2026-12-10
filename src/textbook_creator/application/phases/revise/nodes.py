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

from textbook_creator.application.agents import MAX_ATTEMPTS
from textbook_creator.application.checks import page_problems
from textbook_creator.application.ledger import triage_candidates
from textbook_creator.application.reports import WriterReport
from textbook_creator.application.retries import error_streak
from textbook_creator.application.revisions import check_candidates, import_check_candidates
from textbook_creator.application.services import BookServices, services_of
from textbook_creator.application.site.rebuild import rebuild_site
from textbook_creator.application.versioning import record_version, revision_message
from textbook_creator.common.files import digest, file_stamps, read_json, write_json_atomic
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.ports import BookFiles, RoundsRepository
from textbook_creator.domain.revisions import RevisionItem
from textbook_creator.workflow import NodeContext, NodeResult, Registry

VIOLATION_NOTE = (
    "役割の取り決め違反で無効（直す役が判定や修正項目を、または検査役が原稿を書き換えた）"
)


BASELINE_FILE = "baseline.json"


def paths_of(node_context: NodeContext) -> BookPaths:
    return BookPaths(node_context.project_root)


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
        return NodeResult("missing", note="確定した設計書がない（先に計画と実行を動かす）")
    store = services.revisions
    released = store.release_stale_fixing()
    # 機械の検査を取り込み直す：新しい誤りは採用で足し、もう出てこないものは見送りにする
    before = {item.id: item.status for item in store.items()}
    added = import_check_candidates(services)
    gone = [
        item.id
        for item in store.items()
        if item.status == "declined" and before.get(item.id) not in (None, "declined")
    ]
    counts = store.counts()
    note = f"採用 {counts['accepted']} 件、要確認 {counts['needs_human']} 件"
    if added or gone:
        note += f"（機械の検査：足した {len(added)} 件、もう出てこない {len(gone)} 件）"
    if released:
        note += f"（途中で終わった {len(released)} 件を採用に戻した）"
    return NodeResult(
        "ready",
        updates={
            "requirements": requirements,
            "design_version": f"v{design['version']:03d}",
            "error_streak": 0,
        },
        note=note,
    )


JUDGE_BATCH_SIZE = 12  # 1 セッションで振り分ける修正項目の数（1 件ずつ原稿を開いて確かめるため）


def pick_judge_batch(node_context: NodeContext) -> NodeResult:
    """振り分け役がまだ見ていない候補（読者と仕上げから届いたもの）を、古い順に束で選ぶ。"""
    unjudged = services_of(node_context).revisions.unjudged()
    if not unjudged:
        return NodeResult("none_left", note="振り分ける候補はない")
    batch = sorted(unjudged, key=lambda item: item.id)[:JUDGE_BATCH_SIZE]
    return NodeResult(
        "found",
        updates={"judge_ids": [item.id for item in batch], "error_streak": 0},
        note=(
            f"{len(batch)} 件を振り分ける（残り {len(unjudged)} 件）："
            f"{'、'.join(item.id for item in batch)}"
        ),
    )


def skip_judging(node_context: NodeContext) -> NodeResult:
    """振り分け役が続けて失敗した・取り決めに違反した。この実行では振り分けず、採用した項目を直す。"""
    return NodeResult("skipped", note="振り分けをこの実行では止めた（候補はそのまま残す）")


def pick_revision(node_context: NodeContext) -> NodeResult:
    store = services_of(node_context).revisions
    item = store.next_accepted()
    if item is None:
        return NodeResult("none_left", note="採用した修正項目はもうない")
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
            "failure_reason": None,
            "error_streak": 0,
        },
        note=f"{item.id}（{'、'.join(item.pages)}）{item.problem[:80]}",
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
            "failure_reason": None,
            "error_streak": 0,
            "rewrite_reason": f"修正項目 {item.id}：{reason}",
            "rewrite_continues": continues,
        },
        note=(
            f"{item.id}（{chapter_id} を{'前の試行の続きから' if continues else ''}書き直す）"
            f"{item.problem[:80]}"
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
        chapter.attempts = attempt
        chapter.note = f"修正項目 {item_id} で書き直し、機械の検査と 2 つの検査役に合格"
        services.progress.save_progress(progress)
    added, conflicts = services.ledger.merge(f"修正 {item_id}", candidates, status="candidate")
    item = services.revisions.finish(
        item_id, True, "書き直して、機械の検査と 2 つの検査役に合格", 1
    )
    note = f"{item_id} → {chapter_id} を書き直した"
    if added or conflicts:
        triage = triage_candidates(services)
        new_items = import_check_candidates(services)
        note += (
            f"（台帳の候補 {len(added)} 件、決定と矛盾 {len(conflicts)} 件。{triage.summary()}。"
            f"足した修正項目 {len(new_items)} 件）"
        )
    rebuild_pages(services)
    record_version(services, revision_message(item.id, item.problem, f"{chapter_id} を書き直した"))
    return NodeResult("recorded", note=note)


def record_unrewritten(node_context: NodeContext) -> NodeResult:
    """章の書き直しがこの試行で合格しなかった（章の状態は変えない）。

    試行が残っていれば、原稿はそのままにして次の試行で続ける（#115）。上限に達して要確認に
    なったら、この項目で最初に書き直す前の章に戻す。
    """
    services = services_of(node_context)
    context = node_context.context
    chapter_id, attempt = context["chapter_id"], int(context["attempt"])
    reason = context.get("failure_reason") or "；".join(context.get("gate_problems", [])[:3])
    base_attempt = services.revisions.find(context["revision_id"]).rewrite_base_attempt
    with services.lock.hold():
        progress = services.progress.progress()
        assert progress is not None
        progress.find(chapter_id).attempts = attempt  # 次の試行の記録を別の置き場にする
        services.progress.save_progress(progress)
    item = services.revisions.finish(
        context["revision_id"], False, reason or "書き直せなかった", MAX_ATTEMPTS
    )
    if item.status == "accepted":
        outcome = f"{chapter_id} の書き直しを次の試行で続ける"
        record_version(services, revision_message(item.id, item.problem, outcome))
        return NodeResult("recorded", note=f"{item.id} → {outcome}（{reason[:160]}）")
    restore_chapter(services.paths, services.files, chapter_id, base_attempt or attempt)
    rebuild_pages(services)
    record_version(
        services,
        revision_message(item.id, item.problem, f"{item.status_label}（{chapter_id} は戻した）"),
    )
    return NodeResult(
        "recorded", note=f"{item.id} → {item.status_label}。{chapter_id} は書き直す前に戻した"
    )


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
    data = rounds_of(node_context).round_file(
        item.id, int(context["attempt"]), int(context["round"]), "fixer"
    )
    candidates = WriterReport.model_validate(data).ledger_candidates if data else []
    added, conflicts = services.ledger.merge(f"修正 {item.id}", candidates, status="candidate")
    note = f"{item.id} → 直した"
    if added or conflicts:
        # 振り分けて、承認した決めごとに反する言い方があれば、直す修正項目を足す
        # （このループが続けて直す）
        triage = triage_candidates(services)
        new_items = import_check_candidates(services)
        note += (
            f"（台帳の候補 {len(added)} 件、決定と矛盾 {len(conflicts)} 件。{triage.summary()}。"
            f"足した修正項目 {len(new_items)} 件）"
        )
    record_version(services, revision_message(item.id, item.problem, "直した"))
    return NodeResult("recorded", note=note)


def record_unfixed(node_context: NodeContext) -> NodeResult:
    services = services_of(node_context)
    context = node_context.context
    paths = paths_of(node_context)
    reason = context.get("failure_reason") or "；".join(context.get("gate_problems", [])[:3])
    item = services.revisions.finish(
        context["revision_id"], False, reason or "直らなかった", MAX_ATTEMPTS
    )
    if item.status == "needs_human":
        restore_original(paths, services.files, item.id, item.pages)
        rebuild_pages(services)
    outcome = item.status_label if item.status == "needs_human" else "直らなかった（もう一度直す）"
    record_version(services, revision_message(item.id, item.problem, outcome))
    return NodeResult("recorded", note=f"{item.id} → {item.status_label}（{reason[:160]}）")


def summarize_revisions(node_context: NodeContext) -> NodeResult:
    counts = services_of(node_context).revisions.counts()
    note = f"直した {counts['fixed']} 件、要確認 {counts['needs_human']} 件"
    return NodeResult("some_set_aside" if counts["needs_human"] else "all_fixed", note=note)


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
        "ready", updates={"round": round_number, "error_streak": 0}, note=f"{round_number} 周目"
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
        updates={"materials_digest": materials_digest(node_context)},
        attributes={"book.check.problems": len(problems)},
        note=f"{summary}。機械の検査：{'問題なし' if not problems else f'{len(problems)} 件'}",
    )


def new_problems(node_context: NodeContext) -> list[str]:
    """直しで新しく出た機械の検査の問題（直す前からあったものは除く）。"""
    context = node_context.context
    baseline_path = (
        paths_of(node_context).revision_rounds_dir(context["revision_id"]) / BASELINE_FILE
    )
    baseline = set((read_json(baseline_path) or {}).get("problems", []))
    current = page_problems(services_of(node_context), context["pages"])
    return [problem for problem in current if problem not in baseline]


def check_item_remains(node_context: NodeContext) -> list[str]:
    """機械の検査から来た項目なら、その誤りが消えたか。"""
    item = item_of(node_context)
    if item.source != "check":
        return []
    remaining = {
        (tuple(pages), problem)
        for pages, problem, _, _ in check_candidates(services_of(node_context))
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
    problems = new_problems(node_context) + check_item_remains(node_context)
    for name, label in (("content", "内容の検査"), ("citations", "出典の検査")):
        review = rounds.round_file(context["revision_id"], attempt, round_number, name)
        if review is None:
            problems.append(f"{label}の判定がない")
        elif not review.get("passed"):
            if not review.get("item_resolved", False):
                problems.append(
                    f"{label}：修正項目がまだ直っていない（{review.get('item_note', '')}）"
                )
            if review.get("errors"):
                problems.append(f"{label}：直しで入った誤り {len(review['errors'])} 件")
    if materials_digest(node_context) != context.get("materials_digest"):
        problems.append("検査のあとに原稿・図・コードが変わった（再検査が要る）")
    if not problems:
        return NodeResult("passed", updates={"gate_problems": []}, note="合格")
    return NodeResult(
        "failed",
        updates={"gate_problems": problems, "failure_reason": "；".join(problems[:5])},
        attributes={"book.gate.problems": len(problems)},
        note=f"不合格：{'；'.join(problems[:3])[:300]}",
    )


def revision_mark_invalid(node_context: NodeContext) -> NodeResult:
    return NodeResult("set", updates={"failure_reason": VIOLATION_NOTE}, note=VIOLATION_NOTE)


def domain_view(services: BookServices) -> dict[str, Any] | None:
    """修正項目の表（画面の「本の状態」）。項目がなければ None。"""
    root = services.paths.root
    paths = BookPaths(root)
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
