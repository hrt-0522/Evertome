"""仕上げのグラフの関数のノード（決まった手順なので、プログラムで行う）。

finish（仕上げ）：仕上げを始める → 次の部 →（一貫性レビュー → 図のレビュー）× 部の数
  → 全体を照らすレビュー → 指摘をまとめる →（次の束 → 仕上げエージェント）× 束の数
  → 機械の検査 → 報告を作る（人の確認待ちで終わる）
直す指摘は、レビューごとに最大 BATCH_SIZE 件の束に分け、束ごとに別のセッションで直す。
1 つのセッションに全部を渡すと、確かめ漏れが増え、利用枠の上限で止まったときに失うものも大きい。
ループは置かない。レビューのセッションが失敗し続けた部は、見られなかったことを報告に残して先へ進む。
"""

import shutil
from pathlib import Path
from typing import Any

from evertome.common.files import now_iso, read_json, write_json_atomic
from evertome.generation.application import review_returns
from evertome.generation.application.checks import page_problems
from evertome.generation.application.ledger import triage_candidates
from evertome.generation.application.phases.finish.schemas import AUTO_FIX_KINDS
from evertome.generation.application.retries import NO_FAILURE, error_streak, failure_of
from evertome.generation.application.revisions import import_check_candidates
from evertome.generation.application.services import BookServices, paths_of, services_of
from evertome.generation.application.versioning import finish_message, record_version
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ledger import FINISH_ORIGIN, LedgerCandidate
from evertome.generation.domain.node_notes import Note, checked, note, noted, text_of
from evertome.generation.domain.ports import BookFiles
from evertome.workflow import NodeContext, NodeResult, Registry

FINISH_DECIDED = FINISH_ORIGIN


BATCH_SIZE = 25  # 仕上げエージェントの 1 セッションに渡す指摘の数の上限


APPENDIX_GROUP = "appendices"


def reviews_dir(paths: BookPaths) -> Path:
    return paths.finish_dir / "reviews"


def review_path(paths: BookPaths, name: str) -> Path:
    return reviews_dir(paths) / f"{name}.json"


def groups_of(paths: BookPaths, files: BookFiles, design: dict[str, Any]) -> list[dict[str, Any]]:
    """読む単位：部ごと。付録と表紙は最後に 1 つにまとめる。"""
    groups = []
    for part in design["outline"]["parts"]:
        pages = [{"id": chapter["id"], "title": chapter["title"]} for chapter in part["chapters"]]
        figures = [source.stem for page in pages for source in files.figure_sources(page["id"])]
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
        # 表紙の本文の図（fig-00-…。#80）も、図のレビューで見る
        figures = [source.stem for page in extra for source in files.figure_sources(page["id"])]
        groups.append(
            {"id": APPENDIX_GROUP, "title": "表紙と付録", "pages": extra, "figures": figures}
        )
    return groups


def load_finish(node_context: NodeContext) -> NodeResult:
    """前の仕上げの記録をよけ、直す前の写しを取り、読む単位を決める。"""
    services = services_of(node_context)
    paths = paths_of(node_context)
    design = services.plan.latest_design()
    requirements = services.intake.latest()
    progress = services.progress.progress()
    if design is None or requirements is None or progress is None:
        return NodeResult("missing", **noted("finish_no_design"))
    if progress.counts()["todo"]:
        return NodeResult("missing", **noted("finish_chapters_left"))
    if paths.finish_dir.exists():
        shutil.rmtree(paths.finish_dir)  # 前の仕上げの報告と状態は、新しい仕上げで置き換える
    services.finish_snapshot.snapshot("finish", 1, 1)
    groups = groups_of(paths, services.files, design)
    return NodeResult(
        "ready",
        updates={
            "requirements": requirements,
            "design_version": f"v{design['version']:03d}",
            "groups": groups,
            "group_index": 0,
            "error_streak": 0,
        },
        **noted("finish_groups", count=len(groups), titles=[group["title"] for group in groups]),
    )


def pick_group(node_context: NodeContext) -> NodeResult:
    context = node_context.context
    groups, index = context["groups"], int(context.get("group_index", 0))
    if index >= len(groups):
        return NodeResult("none_left", **noted("finish_all_read"))
    group = groups[index]
    return NodeResult(
        "found",
        updates={"group": group, "error_streak": 0},
        **noted(
            "finish_group",
            title=group["title"],
            pages=len(group["pages"]),
            figures=len(group["figures"]),
        ),
    )


def has_figures(node_context: NodeContext) -> NodeResult:
    group = node_context.context["group"]
    return NodeResult("yes" if group["figures"] else "no")


def next_group(node_context: NodeContext) -> NodeResult:
    return NodeResult(
        "ready", updates={"group_index": int(node_context.context["group_index"]) + 1}
    )


def review_name(node_context: NodeContext, kind: str) -> tuple[str, Note]:
    """レビューの記録の名前と、報告に出す題。kind は text・figures・cross。"""
    if kind == "cross":
        return "zz-cross", note("finish_review_title_cross")
    group = node_context.context["group"]
    return f"{group['id']}-{kind}", note("finish_review_title", part=group["title"], review=kind)


def give_up(node_context: NodeContext, kind: str) -> NodeResult:
    """セッションのエラーが続いたレビューは、見られなかったこととして残して先へ進む。"""
    name, title = review_name(node_context, kind)
    write_json_atomic(
        review_path(paths_of(node_context), name),
        {
            "title": title.text(),
            "summary": "",
            "findings": [],
            "limitations": "セッションのエラーが続き、このレビューはできなかった",
        },
    )
    return NodeResult("set", **noted("finish_review_failed", title=title))


def give_up_part_review(node_context: NodeContext) -> NodeResult:
    return give_up(node_context, "text")


def give_up_figure_review(node_context: NodeContext) -> NodeResult:
    return give_up(node_context, "figures")


def give_up_cross_review(node_context: NodeContext) -> NodeResult:
    return give_up(node_context, "cross")


def merge_findings(node_context: NodeContext) -> NodeResult:
    """レビューの指摘を、直すもの（表記・用語・言い回し・図）と人が判断するもの（食い違い）に分け、
    部ごとのレビューが書き出した決めごとを台帳の候補として足す（人が承認するまで使わない）。"""
    services = services_of(node_context)
    paths = paths_of(node_context)
    held = review_returns.held_pages(services)
    automatic, human = [], []
    added_total, conflicts_total = 0, 0
    ledger = services.ledger
    for path in sorted(reviews_dir(paths).glob("*.json")):
        review = read_json(path) or {}
        for finding in review.get("findings", []):
            finding = {**finding, "review": path.stem}
            (
                automatic
                if finding["kind"] in AUTO_FIX_KINDS
                and not finding.get("touches_code")
                and not held.intersection(finding["pages"])
                else human
            ).append(finding)
        candidates = [
            LedgerCandidate.model_validate(candidate)
            for candidate in review.get("ledger_candidates", [])
        ]
        if candidates:
            added, conflicts = ledger.merge(FINISH_DECIDED, candidates, status="candidate")
            added_total += len(added)
            conflicts_total += len(conflicts)
    automatic = [{"番号": number, **finding} for number, finding in enumerate(automatic)]
    write_json_atomic(
        paths.finish_dir / "findings.json",
        {
            "automatic": automatic,
            "batches": batches_of(automatic),
            "human": human,
            "ledger": {"candidates": added_total, "conflicts": conflicts_total},
        },
    )
    write_json_atomic(finisher_path(paths), {"summary": "", "batches": [], "results": []})
    # 台帳の候補を振り分ける。人には聞かず決め切る（docs/design/decision-ledger.md。#47 の A1）
    triage = triage_candidates(services)
    return NodeResult(
        "has_fixes" if automatic else "no_fixes",
        updates={"finisher_batch": 0, "automatic_findings": [], "error_streak": 0},
        **noted(
            "finish_triaged",
            automatic=len(automatic),
            human=len(human),
            candidates=added_total,
            conflicts=conflicts_total,
            triage=triage.note(),
        ),
    )


def batches_of(findings: list[dict[str, Any]]) -> list[list[int]]:
    """直す指摘の番号を、レビューごとに最大 BATCH_SIZE 件の束に分ける。"""
    by_review: dict[str, list[int]] = {}
    for finding in findings:
        by_review.setdefault(finding.get("review", ""), []).append(finding["番号"])
    return [
        numbers[start : start + BATCH_SIZE]
        for numbers in by_review.values()
        for start in range(0, len(numbers), BATCH_SIZE)
    ]


def finisher_path(paths: BookPaths) -> Path:
    return paths.finish_dir / "finisher.json"


def pick_batch(node_context: NodeContext) -> NodeResult:
    findings = read_json(paths_of(node_context).finish_dir / "findings.json") or {}
    batches = findings.get("batches", [])
    index = int(node_context.context.get("finisher_batch", 0))
    if index >= len(batches):
        return NodeResult("none_left", **noted("finish_no_batches"))
    by_number = {finding["番号"]: finding for finding in findings.get("automatic", [])}
    batch = [by_number[number] for number in batches[index]]
    return NodeResult(
        "found",
        updates={"automatic_findings": batch, "error_streak": 0},
        **noted(
            "finish_batch",
            number=index + 1,
            total=len(batches),
            count=len(batch),
            review=batch[0].get("review", ""),
        ),
    )


def record_batch(paths: BookPaths, batch: list[dict[str, Any]], summary: str, results) -> dict:
    """束の結果を finisher.json に足す。報告のなかった指摘は、直さなかったとして残す。"""
    data = read_json(finisher_path(paths)) or {"summary": "", "batches": [], "results": []}
    numbers = [finding["番号"] for finding in batch]
    reported = {result["finding"]: result for result in results if result["finding"] in numbers}
    batch_results = [
        reported.get(number)
        or {
            "finding": number,
            "done": False,
            "note": "仕上げエージェントの報告になかった",
            "unseen": True,
        }
        for number in numbers
    ]
    data["batches"].append({"summary": summary, "findings": numbers})
    data["results"] += batch_results
    data["summary"] = "\n\n".join(item["summary"] for item in data["batches"] if item["summary"])
    write_json_atomic(finisher_path(paths), data)
    return {
        "done": sum(1 for result in batch_results if result["done"]),
        "total": len(batch_results),
    }


def skip_batch(node_context: NodeContext) -> NodeResult:
    """セッションのエラーが続いた束・取り決めに違反した束は、直さなかったとして残して次の束へ。"""
    context = node_context.context
    # セッションのエラーが続いたときは error_streak が理由を入れる。ないのは取り決めに違反したとき
    reason = failure_of(context) or note("finish_violation")
    batch = context.get("automatic_findings", [])
    record_batch(
        paths_of(node_context),
        batch,
        "",
        [
            {"finding": finding["番号"], "done": False, "note": text_of(reason), "unseen": True}
            for finding in batch
        ],
    )
    return NodeResult(
        "set",
        updates={
            "finisher_batch": int(context.get("finisher_batch", 0)) + 1,
            **NO_FAILURE,
        },
        **noted("finish_batch_skipped", count=len(batch), reason=reason),
    )


def finish_checks(node_context: NodeContext) -> NodeResult:
    """仕上げエージェントが直した差分を作り、機械の検査を全ページに 1 回通す。"""
    services = services_of(node_context)
    paths = paths_of(node_context)
    _, summary = services.finish_snapshot.write_diff("finish", 1, 1)
    problems = page_problems(services, services.files.all_pages())
    write_json_atomic(
        paths.finish_dir / "checks.json", {"summary": summary.text(), "problems": problems}
    )
    return NodeResult(
        "ready",
        attributes={"book.check.problems": len(problems)},
        **checked(summary, problems).result(),
    )


def human_items(services: BookServices, human: list[dict[str, Any]]) -> list[str]:
    """人が判断する指摘を、修正項目の候補にする（前に同じものを作っていれば作り直さない）。"""
    store = services.revisions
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
    """報告を作り、仕上げを終える（人には返さず、ここから修正のフェーズ）。"""
    services = services_of(node_context)
    paths = paths_of(node_context)
    design = services.plan.latest_design() or {"outline": {}}
    findings = read_json(paths.finish_dir / "findings.json") or {}
    finisher = read_json(finisher_path(paths)) or {}
    checks = read_json(paths.finish_dir / "checks.json") or {}
    progress = services.progress.progress()
    reviews = [
        {"name": path.stem, **(read_json(path) or {})}
        for path in sorted(reviews_dir(paths).glob("*.json"))
    ]
    # 掲載コードは本文と一緒に直して動かし直すので、仕上げ役が気づいた分も修正に回す。
    # セッションが落ちたなどで、だれも見ていない指摘も回す（判断して残したものは回さない）
    to_revise = {
        r["finding"] for r in finisher.get("results", []) if r.get("needs_code") or r.get("unseen")
    }
    automatic = findings.get("automatic", [])
    left = [finding for finding in automatic if finding["番号"] in to_revise]
    item_ids = human_items(services, [*findings.get("human", []), *left])
    # 機械で確かめられる誤り（台帳に反する言い方、出典の URL の食い違いなど）は、
    # 採用の修正項目にする。修正のフェーズで、直すループが直す
    check_items = [item.id for item in import_check_candidates(services)]
    report = {
        "created_at": now_iso(),
        "run": node_context.run_id,
        "reviews": reviews,
        "automatic": automatic,
        "finisher": finisher,
        "human": findings.get("human", []),
        "human_items": item_ids,
        "check_items": check_items,
        "ledger_candidates": len(services.ledger.candidates()),
        "ledger": findings.get("ledger", {}),
        "checks": checks,
        "diff": "finish/changes.diff",
        "needs_human_chapters": [
            {
                "id": chapter.id,
                "title": chapter.title,
                "note": chapter.note,
                "note_code": chapter.note_code or None,
                "note_values": chapter.note_values,
            }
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
    services.finish.mark_completed()
    fixed = sum(1 for result in finisher.get("results", []) if result.get("done"))
    record_version(services, finish_message(fixed, len(item_ids)))
    return NodeResult(
        "ready",
        **noted("finish_reported", fixed=fixed, items=len(item_ids)),
    )


def domain_view(services: BookServices) -> dict[str, Any] | None:
    paths = services.paths
    state = services.finish.state()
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
        pick_batch,
        skip_batch,
        finish_checks,
        write_report,
    ):
        registry.function()(function)
    for name in ("part_review", "figure_review", "cross_review", "finisher"):
        registry.function(f"{name}_error")(error_streak)
