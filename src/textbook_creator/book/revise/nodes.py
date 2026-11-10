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
from pathlib import Path
from typing import Any

from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.requirements import IntakeStore
from textbook_creator.book.revise.checks import check_candidates, import_check_candidates
from textbook_creator.book.revise.items import RevisionItem, RevisionStore
from textbook_creator.book.revise.triage import triage_candidates
from textbook_creator.book.workspace import BookPaths
from textbook_creator.book.write.ledger import Ledger
from textbook_creator.book.write.nodes import error_streak, machine_check
from textbook_creator.book.write.roles import MAX_ATTEMPTS
from textbook_creator.book.write.schemas import WriterReport
from textbook_creator.book.write.site import CITATION, build_all_pages, read_references
from textbook_creator.book.write.store import WriteStore, digest
from textbook_creator.engine import NodeContext, NodeResult, Registry
from textbook_creator.engine.agents.executor import file_stamps
from textbook_creator.engine.io import read_json, write_json_atomic

VIOLATION_NOTE = (
    "役割の取り決め違反で無効（直す役が判定や修正項目を、または検査役が原稿を書き換えた）"
)
BASELINE_FILE = "baseline.json"


class RevisionRounds(WriteStore):
    """修正項目ごとの周の記録（revise/rounds/<項目>/）。写しと差分は、直すページすべてにわたる。"""

    def __init__(self, paths: BookPaths, pages: list[str]) -> None:
        super().__init__(paths)
        self.pages = pages

    def round_dir(self, chapter_id: str, attempt: int, round_number: int) -> Path:
        return self.paths.revision_rounds_dir(chapter_id) / f"{attempt}-{round_number}"

    def materials(self, chapter_id: str) -> list[Path]:
        return self.paths.page_materials(self.pages)


def paths_of(node_context: NodeContext) -> BookPaths:
    return BookPaths(node_context.project_root)


def item_of(node_context: NodeContext) -> RevisionItem:
    return RevisionStore(paths_of(node_context)).find(node_context.context["revision_id"])


def rounds_of(node_context: NodeContext) -> RevisionRounds:
    return RevisionRounds(paths_of(node_context), list(node_context.context["pages"]))


def chapter_pages(design: dict[str, Any], pages: list[str]) -> list[str]:
    chapters = {
        chapter["id"] for part in design["outline"]["parts"] for chapter in part["chapters"]
    }
    return [page for page in pages if page in chapters]


def page_problems(root: Path, pages: list[str]) -> list[str]:
    """直すページの機械の検査。章は実行フェーズと同じ検査、付録と表紙はページの組み立てだけを見る。"""
    paths = BookPaths(root)
    design = PlanStore(paths).latest_design()
    if design is None:
        return ["確定した設計書がない"]
    chapters = chapter_pages(design, pages)
    problems: list[str] = []
    for chapter_id in chapters:
        problems += [f"{chapter_id}：{problem}" for problem in machine_check(root, chapter_id)]
    others = [page for page in pages if page not in chapters]
    if others:
        build_all_pages(paths, design["outline"])
    for page_id in others:
        references_path = paths.references_path(page_id)
        if references_path.exists():
            _, reference_problems = read_references(references_path.read_text(encoding="utf-8"))
            problems += [f"{page_id}：{problem}" for problem in reference_problems]
        built = paths.build_dir / "index.html" if page_id == "index" else paths.page_path(page_id)
        if built.exists() and CITATION.search(built.read_text(encoding="utf-8")):
            problems.append(f"{page_id}：ページに置き換わっていない {{{{キー}}}} が残っている")
    return problems


def materials_digest(node_context: NodeContext) -> str:
    return digest(file_stamps(paths_of(node_context).page_materials(node_context.context["pages"])))


# ---- 修正のグラフ ----


def load_revisions(node_context: NodeContext) -> NodeResult:
    paths = paths_of(node_context)
    design = PlanStore(paths).latest_design()
    requirements = IntakeStore(paths.requirements_dir).latest()
    if design is None or requirements is None:
        return NodeResult("missing", note="確定した設計書がない（先に計画と実行を動かす）")
    store = RevisionStore(paths)
    released = store.release_stale_fixing()
    # 機械の検査を取り込み直す：新しい誤りは採用で足し、もう出てこないものは見送りにする
    before = {item.id: item.status for item in store.items()}
    added = import_check_candidates(paths)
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
    unjudged = RevisionStore(paths_of(node_context)).unjudged()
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
    store = RevisionStore(paths_of(node_context))
    item = store.next_accepted()
    if item is None:
        return NodeResult("none_left", note="採用した修正項目はもうない")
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


def restore_original(paths: BookPaths, item_id: str, pages: list[str]) -> None:
    """直す前の写し（1 回目の試行の 1 周目）に、直すページを戻す。"""
    before_dir = paths.revision_rounds_dir(item_id) / "1-1" / "before"
    if not before_dir.exists():
        return
    originals = {
        path.relative_to(before_dir): path for path in before_dir.rglob("*") if path.is_file()
    }
    for current in paths.page_materials(pages):
        relative = current.relative_to(paths.root)
        if relative not in originals:
            current.unlink()  # 直しで増えたファイル
    for relative, original in originals.items():
        target = paths.root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, target)


def record_fixed(node_context: NodeContext) -> NodeResult:
    context = node_context.context
    paths = paths_of(node_context)
    item = RevisionStore(paths).finish(
        context["revision_id"], True, "機械の検査と 2 つの検査役に合格", MAX_ATTEMPTS
    )
    data = rounds_of(node_context).round_file(
        item.id, int(context["attempt"]), int(context["round"]), "fixer"
    )
    candidates = WriterReport.model_validate(data).ledger_candidates if data else []
    added, conflicts = Ledger(paths).merge(f"修正 {item.id}", candidates, status="candidate")
    note = f"{item.id} → 直した"
    if added or conflicts:
        # 振り分けて、承認した決めごとに反する言い方があれば、直す修正項目を足す
        # （このループが続けて直す）
        triage = triage_candidates(paths)
        new_items = import_check_candidates(paths)
        note += (
            f"（台帳の候補 {len(added)} 件、決定と矛盾 {len(conflicts)} 件。{triage.summary()}。"
            f"足した修正項目 {len(new_items)} 件）"
        )
    return NodeResult("recorded", note=note)


def record_unfixed(node_context: NodeContext) -> NodeResult:
    context = node_context.context
    paths = paths_of(node_context)
    reason = context.get("failure_reason") or "；".join(context.get("gate_problems", [])[:3])
    item = RevisionStore(paths).finish(
        context["revision_id"], False, reason or "直らなかった", MAX_ATTEMPTS
    )
    if item.status == "needs_human":
        restore_original(paths, item.id, item.pages)
        design = PlanStore(paths).latest_design()
        if design is not None:
            build_all_pages(paths, design["outline"])
    return NodeResult("recorded", note=f"{item.id} → {item.status_label}（{reason[:160]}）")


def summarize_revisions(node_context: NodeContext) -> NodeResult:
    counts = RevisionStore(paths_of(node_context)).counts()
    note = f"直した {counts['fixed']} 件、要確認 {counts['needs_human']} 件"
    return NodeResult("some_set_aside" if counts["needs_human"] else "all_fixed", note=note)


# ---- 項目の試行のグラフ ----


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
            baseline_path, {"problems": page_problems(node_context.project_root, context["pages"])}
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
    problems = page_problems(node_context.project_root, context["pages"])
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
    current = page_problems(node_context.project_root, context["pages"])
    return [problem for problem in current if problem not in baseline]


def check_item_remains(node_context: NodeContext) -> list[str]:
    """機械の検査から来た項目なら、その誤りが消えたか。"""
    item = item_of(node_context)
    if item.source != "check":
        return []
    remaining = {
        (tuple(pages), problem) for pages, problem, _ in check_candidates(paths_of(node_context))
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


def domain_view(root: Path) -> dict[str, Any] | None:
    """修正項目の表（画面の「本の状態」）。項目がなければ None。"""
    paths = BookPaths(root)
    if not paths.revision_items_path.exists():
        return None
    store = RevisionStore(paths)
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
