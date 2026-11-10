"""仕上げのグラフの関数のノード（決まった手順なので、プログラムで行う）。

finish（仕上げ）：仕上げを始める → 次の部 →（一貫性レビュー → 図のレビュー）× 部の数
  → 全体を照らすレビュー → 指摘をまとめる → 仕上げエージェント（直す指摘があれば）
  → 機械の検査 → 報告を作る（人の確認待ちで終わる）
ループは置かない。レビューのセッションが失敗し続けた部は、見られなかったことを報告に残して先へ進む。
"""

import shutil
from pathlib import Path
from typing import Any

from textbook_creator.book.finish.schemas import AUTO_FIX_KINDS
from textbook_creator.book.finish.state import finish_state, mark_awaiting
from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.requirements import IntakeStore
from textbook_creator.book.revise.items import RevisionStore
from textbook_creator.book.revise.nodes import page_problems
from textbook_creator.book.workspace import BookPaths
from textbook_creator.book.write.ledger import Ledger
from textbook_creator.book.write.nodes import error_streak
from textbook_creator.book.write.schemas import LedgerCandidate
from textbook_creator.book.write.store import WriteStore
from textbook_creator.engine import NodeContext, NodeResult, Registry
from textbook_creator.engine.io import now_iso, read_json, write_json_atomic

FINISH_DECIDED = "仕上げ"
APPENDIX_GROUP = "appendices"


class FinishSnapshot(WriteStore):
    """仕上げエージェントが直す前の写しと差分（finish/before、finish/changes.diff）。全ページにわたる。"""

    def round_dir(self, chapter_id: str, attempt: int, round_number: int) -> Path:
        return self.paths.finish_dir

    def materials(self, chapter_id: str) -> list[Path]:
        return self.paths.page_materials(self.paths.all_pages())


def paths_of(node_context: NodeContext) -> BookPaths:
    return BookPaths(node_context.project_root)


def reviews_dir(paths: BookPaths) -> Path:
    return paths.finish_dir / "reviews"


def review_path(paths: BookPaths, name: str) -> Path:
    return reviews_dir(paths) / f"{name}.json"


def groups_of(paths: BookPaths, design: dict[str, Any]) -> list[dict[str, Any]]:
    """読む単位：部ごと。付録と表紙は最後に 1 つにまとめる。"""
    groups = []
    for part in design["outline"]["parts"]:
        pages = [{"id": chapter["id"], "title": chapter["title"]} for chapter in part["chapters"]]
        figures = [source.stem for page in pages for source in paths.figure_sources(page["id"])]
        groups.append(
            {"id": part["id"], "title": part["title"], "pages": pages, "figures": figures}
        )
    extra = [
        {"id": appendix["id"], "title": appendix["title"]}
        for appendix in design["outline"].get("appendices", [])
    ]
    if paths.draft_path("index").exists():
        extra.insert(0, {"id": "index", "title": "表紙の本文"})
    if extra:
        groups.append({"id": APPENDIX_GROUP, "title": "表紙と付録", "pages": extra, "figures": []})
    return groups


# ---- グラフ ----


def load_finish(node_context: NodeContext) -> NodeResult:
    """前の仕上げの記録をよけ、直す前の写しを取り、読む単位を決める。"""
    paths = paths_of(node_context)
    design = PlanStore(paths).latest_design()
    requirements = IntakeStore(paths.requirements_dir).latest()
    progress = WriteStore(paths).progress()
    if design is None or requirements is None or progress is None:
        return NodeResult("missing", note="設計書か進み具合がない（先に計画と実行を動かす）")
    if progress.counts()["todo"]:
        return NodeResult("missing", note="これからの章がある（先に実行で全章を書く）")
    if paths.finish_dir.exists():
        shutil.rmtree(paths.finish_dir)  # 前の仕上げの報告と状態は、新しい仕上げで置き換える
    FinishSnapshot(paths).snapshot("finish", 1, 1)
    groups = groups_of(paths, design)
    return NodeResult(
        "ready",
        updates={
            "requirements": requirements,
            "design_version": f"v{design['version']:03d}",
            "groups": groups,
            "group_index": 0,
            "error_streak": 0,
        },
        note=f"{len(groups)} の部を読む（{'、'.join(group['title'] for group in groups)}）",
    )


def pick_group(node_context: NodeContext) -> NodeResult:
    context = node_context.context
    groups, index = context["groups"], int(context.get("group_index", 0))
    if index >= len(groups):
        return NodeResult("none_left", note="すべての部を読んだ")
    group = groups[index]
    return NodeResult(
        "found",
        updates={"group": group, "error_streak": 0},
        note=f"{group['title']}（{len(group['pages'])} ページ、図 {len(group['figures'])} 枚）",
    )


def has_figures(node_context: NodeContext) -> NodeResult:
    group = node_context.context["group"]
    return NodeResult("yes" if group["figures"] else "no")


def next_group(node_context: NodeContext) -> NodeResult:
    return NodeResult(
        "ready", updates={"group_index": int(node_context.context["group_index"]) + 1}
    )


def review_name(node_context: NodeContext, kind: str) -> tuple[str, str]:
    """レビューの記録の名前と、報告に出す題。kind は text・figures・cross。"""
    if kind == "cross":
        return "zz-cross", "全体を照らすレビュー"
    group = node_context.context["group"]
    label = "一貫性" if kind == "text" else "図"
    return f"{group['id']}-{kind}", f"{group['title']}（{label}）"


def give_up(node_context: NodeContext, kind: str) -> NodeResult:
    """セッションのエラーが続いたレビューは、見られなかったこととして残して先へ進む。"""
    name, title = review_name(node_context, kind)
    write_json_atomic(
        review_path(paths_of(node_context), name),
        {
            "title": title,
            "summary": "",
            "findings": [],
            "limitations": "セッションのエラーが続き、このレビューはできなかった",
        },
    )
    return NodeResult("set", note=f"{title} はできなかった")


def give_up_part_review(node_context: NodeContext) -> NodeResult:
    return give_up(node_context, "text")


def give_up_figure_review(node_context: NodeContext) -> NodeResult:
    return give_up(node_context, "figures")


def give_up_cross_review(node_context: NodeContext) -> NodeResult:
    return give_up(node_context, "cross")


def merge_findings(node_context: NodeContext) -> NodeResult:
    """レビューの指摘を、直すもの（表記・用語・言い回し・図）と人が判断するもの（食い違い）に分け、
    部ごとのレビューが書き出した決めごとを台帳の候補として足す（人が承認するまで使わない）。"""
    paths = paths_of(node_context)
    automatic, human = [], []
    added_total, conflicts_total = 0, 0
    ledger = Ledger(paths)
    for path in sorted(reviews_dir(paths).glob("*.json")):
        review = read_json(path) or {}
        for finding in review.get("findings", []):
            finding = {**finding, "review": path.stem}
            (automatic if finding["kind"] in AUTO_FIX_KINDS else human).append(finding)
        candidates = [
            LedgerCandidate.model_validate(candidate)
            for candidate in review.get("ledger_candidates", [])
        ]
        if candidates:
            added, conflicts = ledger.merge(FINISH_DECIDED, candidates, status="candidate")
            added_total += len(added)
            conflicts_total += len(conflicts)
    write_json_atomic(
        paths.finish_dir / "findings.json",
        {
            "automatic": automatic,
            "human": human,
            "ledger": {"candidates": added_total, "conflicts": conflicts_total},
        },
    )
    return NodeResult(
        "has_fixes" if automatic else "no_fixes",
        updates={"automatic_findings": automatic},
        note=(
            f"直す指摘 {len(automatic)} 件、人が判断する指摘 {len(human)} 件、"
            f"台帳の候補 {added_total} 件（決定と矛盾 {conflicts_total} 件）"
        ),
    )


def finish_checks(node_context: NodeContext) -> NodeResult:
    """仕上げエージェントが直した差分を作り、機械の検査を全ページに 1 回通す。"""
    paths = paths_of(node_context)
    _, summary = FinishSnapshot(paths).write_diff("finish", 1, 1)
    problems = page_problems(node_context.project_root, paths.all_pages())
    write_json_atomic(paths.finish_dir / "checks.json", {"summary": summary, "problems": problems})
    return NodeResult(
        "ready",
        attributes={"book.check.problems": len(problems)},
        note=f"{summary}。機械の検査：{'問題なし' if not problems else f'{len(problems)} 件'}",
    )


def human_items(paths: BookPaths, human: list[dict[str, Any]]) -> list[str]:
    """人が判断する指摘を、修正項目の候補にする（前に同じものを作っていれば作り直さない）。"""
    store = RevisionStore(paths)
    known = {(tuple(item.pages), item.problem) for item in store.items() if item.source == "finish"}
    ids = []
    for finding in human:
        pages = finding.get("pages") or []
        problem = f"［{finding.get('location', '')}］{finding['problem']}"
        if not pages or (tuple(pages), problem) in known:
            continue
        item = store.add("finish", pages, problem, request=finding.get("fix", ""))
        known.add((tuple(pages), problem))
        ids.append(item.id)
    return ids


def write_report(node_context: NodeContext) -> NodeResult:
    """報告を作り、人の確認待ちにする。"""
    paths = paths_of(node_context)
    design = PlanStore(paths).latest_design() or {"outline": {}}
    findings = read_json(paths.finish_dir / "findings.json") or {}
    finisher = read_json(paths.finish_dir / "finisher.json") or {}
    checks = read_json(paths.finish_dir / "checks.json") or {}
    progress = WriteStore(paths).progress()
    reviews = [
        {"name": path.stem, **(read_json(path) or {})}
        for path in sorted(reviews_dir(paths).glob("*.json"))
    ]
    item_ids = human_items(paths, findings.get("human", []))
    report = {
        "created_at": now_iso(),
        "reviews": reviews,
        "automatic": findings.get("automatic", []),
        "finisher": finisher,
        "human": findings.get("human", []),
        "human_items": item_ids,
        "ledger": findings.get("ledger", {}),
        "checks": checks,
        "diff": "finish/changes.diff",
        "needs_human_chapters": [
            {"id": chapter.id, "title": chapter.title, "note": chapter.note}
            for chapter in (progress.chapters if progress else [])
            if chapter.status == "needs_human"
        ],
        "assumptions": design["outline"].get("assumptions", []),
        "ledger_conflicts": (
            paths.conflicts_path.read_text(encoding="utf-8")
            if paths.conflicts_path.exists()
            else ""
        ),
        "limitations": [
            f"{review.get('title', review['name'])}：{review['limitations']}"
            for review in reviews
            if review.get("limitations")
        ],
    }
    write_json_atomic(paths.finish_report_path, report)
    mark_awaiting(paths)
    fixed = sum(1 for result in finisher.get("results", []) if result.get("done"))
    return NodeResult(
        "ready",
        note=f"報告を作った。直した指摘 {fixed} 件、修正項目の候補 {len(item_ids)} 件。確認待ち",
    )


def domain_view(root: Path) -> dict[str, Any] | None:
    paths = BookPaths(root)
    state = finish_state(paths)
    report = read_json(paths.finish_report_path)
    if not state or report is None:
        return None
    return {
        "title": "仕上げ（"
        + ("完成" if state.get("status") == "completed" else "あなたの確認待ち")
        + "）",
        "columns": ["レビュー", "所見", "指摘", "見られなかったこと"],
        "rows": [
            [
                review.get("title", review["name"]),
                review.get("summary", "")[:160],
                len(review.get("findings", [])),
                review.get("limitations", "")[:120],
            ]
            for review in report.get("reviews", [])
        ],
    }


def register(registry: Registry) -> None:
    for function in (
        load_finish,
        pick_group,
        has_figures,
        next_group,
        give_up_part_review,
        give_up_figure_review,
        give_up_cross_review,
        merge_findings,
        finish_checks,
        write_report,
    ):
        registry.function()(function)
    for name in ("part_review", "figure_review", "cross_review", "finisher"):
        registry.function(f"{name}_error")(error_streak)
