"""白紙からの検証と、停止中の検証本の再検査。配布や控えの登録はしない。"""

import argparse
import asyncio
import hashlib
import json
import re
import shutil
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from evertome.common.files import read_json
from evertome.entrypoints.bootstrap import book_app, make_runner, open_book
from evertome.entrypoints.observing import configure_span_files
from evertome.generation.adapters.claude.login import AppLogin
from evertome.generation.adapters.rendering.browser import BrowserRenderer
from evertome.generation.adapters.storage.library import Library
from evertome.generation.application.app import (
    REVISE_GRAPH,
    automatic_revision,
    following,
    next_graph,
)
from evertome.generation.application.books import commit_requirements, intake
from evertome.generation.application.checks import page_problems
from evertome.generation.application.phases.finish.nodes import groups_of
from evertome.generation.application.review.returns import current, stopped
from evertome.generation.application.services import BookServices
from evertome.generation.application.site import quality
from evertome.generation.application.site.rebuild import build_site_from_sources
from evertome.generation.domain.book import Progress
from evertome.generation.domain.evidence import fingerprint, plan_review_key

Data = dict[str, Any]

REQUIREMENTS = {
    "title": "代表値を選ぶ",
    "theme": "外れ値のあるデータで平均と中央値を使い分ける",
    "audience": "統計を初めて学ぶ人",
    "prerequisites": "四則演算のみ",
    "goals": ["外れ値の影響を説明できる", "初見の例で目的に適した代表値を選び理由を述べられる"],
    "in_scope": ["平均", "中央値", "外れ値の影響"],
    "volume": "ごく短い1章",
    "style": "です・ます",
    "sources_policy": "定義は公的統計機関の一次資料で確認する",
    "constraints": ["数直線の図で値を足す・動かすと平均と中央値がその場で変わる"],
    "done_definition": "初見のデータで選んだ理由を自分で見直せる",
}


async def generate(destination: Path, requirements: Data) -> Path:
    if not AppLogin().status().configured:
        raise SystemExit("アプリ専用の公式SDKログイン未設定。生成は開始しません。")
    destination.mkdir(parents=True, exist_ok=False)
    book = Library(destination).create(requirements["title"], simulate=False, experiment=True)
    services = open_book(book.root)
    intake(services, False).edit_draft(requirements)
    commit_requirements(services, False)
    async with asyncio.timeout(7200):
        await drive(book.root)
    return book.root


async def drive(root: Path) -> None:
    services = open_book(root)
    graph = next_graph(services)
    while not stopped(services):
        if graph == REVISE_GRAPH and not automatic_revision(services):
            break
        runner = make_runner(book_app(root, graph), simulate=False)
        result = await runner.start(graph, {})
        upcoming = following(services, graph, result.status)
        if upcoming is None:
            if (
                result.status != "completed"
                or graph == REVISE_GRAPH
                or not automatic_revision(services)
            ):
                break
            upcoming = REVISE_GRAPH
        graph = upcoming


def calls(root: Path) -> list[Data]:
    rows = []
    for path in sorted((root / "runs").glob("*/spans.jsonl")):
        with path.open(encoding="utf-8") as spans:
            for line in spans:
                span = json.loads(line)
                a = span.get("attributes", {})
                if a.get("gen_ai.operation.name") != "invoke_agent":
                    continue
                rows.append(
                    dict(
                        run=path.parent.name,
                        span=span["span_id"],
                        role=a.get("gen_ai.agent.name"),
                        source=a.get("evertome.agent.source", "unknown"),
                        model=a.get("gen_ai.response.model"),
                        part=a.get("graphloop.context.current_part"),
                        chapter=a.get("graphloop.context.chapter_id"),
                        revision=a.get("graphloop.context.revision_id"),
                        attempt=a.get("graphloop.context.attempt"),
                        round=a.get("graphloop.context.round"),
                        outcome=a.get("graphloop.outcome"),
                        review=a.get("evertome.review.sha256"),
                        validation=a.get("evertome.agent.validation"),
                        input=a.get("evertome.agent.input_sha256"),
                        output=a.get("evertome.agent.output_sha256"),
                    )
                )
    return rows


def _matches_execution(
    row: Data, revision: str | None, chapter: str, verdict: Data, expected: Data
) -> bool:
    return (
        row["outcome"] == "done"
        and row["chapter"] == (revision or chapter)
        and (not revision or row["revision"] == revision)
        and all(row[k] == verdict.get(k) for k in ("run", "attempt", "round"))
        and row["role"] in expected
        and row.get("review") == expected[row["role"]]
    )


def final_evidence(
    chapter: str, verdict: Data, valid: list[Data], pages: dict[str, list[str]]
) -> bool:
    """執筆は章、部分改稿は修正項目を実行単位とする。別の周の成功は流用しない。"""
    revision = verdict.get("revision")
    hashes = verdict.get("review_hashes", {})
    if not verdict.get("passed") or not all(hashes.get(k) for k in ("content", "citations")):
        return False
    if revision and chapter not in pages.get(revision, []):
        return False
    prefix = "revision_" if revision else ""
    expected = {
        "fixer" if revision else "writer": None,
        prefix + "content_reviewer": hashes["content"],
        prefix + "citation_reviewer": hashes["citations"],
    }
    for row in valid:
        if _matches_execution(row, revision, chapter, verdict, expected):
            del expected[row["role"]]
    return not expected


def successful(rows: list[Data]) -> list[Data]:
    return [
        a
        for a in rows
        if a["source"] in ("claude-agent-sdk", "openai-codex")
        and a["model"]
        and all(re.fullmatch("[0-9a-f]{64}", a[k] or "") for k in ("input", "output"))
        and a["outcome"] == ("passed" if a["role"] == "plan_reviewer" else "done")
    ]


def plan_evidence(plan: Data, report: Data, valid: list[Data]) -> bool:
    if (
        plan["requirements"] != report["requirements"]
        or plan["parts"] != report["parts"]
        or plan["errors"]
    ):
        return False
    if "design" in report:
        return approved_chain(plan, report, valid)
    rows = [a for a in valid if a["run"] == plan["run"]]
    return (
        any(a["role"] == "planner_outline" for a in rows)
        and set(plan["parts"]) <= {a["part"] for a in rows if a["role"] == "planner_detail"}
        and any(a["role"] == "plan_reviewer" and a["round"] == plan["round"] for a in rows)
    )


def _plan_roles(plan: Data, valid: list[Data]) -> bool:
    run = plan["run"]
    rows = [a for a in valid if a["run"] == run]
    if not any(
        a["role"] == "plan_reviewer"
        and a["round"] == plan["round"]
        and a.get("review") == plan_review_key(plan)
        for a in rows
    ):
        return False
    outline = plan.get("outline_round")
    if outline and not any(a["role"] == "planner_outline" and a["round"] == outline for a in rows):
        return False
    details = plan.get("detail_runs", {})
    executed = {(a["part"], a["round"]) for a in rows if a["role"] == "planner_detail"}
    return set(details) <= set(plan["parts"]) and details.items() <= executed


def _inherited(plan: Data, parent: Data) -> bool:
    outline = plan.get("outline_round")
    details = plan.get("detail_runs", {})
    if (
        parent["version"] + 1 != plan["version"]
        or parent["parts"].keys() != plan["parts"].keys()
        or (not outline and parent["outline"] != plan["outline"])
        or any(parent["parts"][k] != v for k, v in plan["parts"].items() if k not in details)
    ):
        return False
    return True


def approved_chain(plan: Data, report: Data, valid: list[Data]) -> bool:
    """採用版から各親版へ。未変更の部だけ親の証跡を使える。"""
    if plan.get("design") != report["design"] or plan.get("outline") != report.get("outline"):
        return False
    seen = set()
    while True:
        run = plan["run"]
        if run in seen or plan["errors"] or plan["requirements"] != report["requirements"]:
            return False
        seen.add(run)
        if not _plan_roles(plan, valid):
            return False
        outline = plan.get("outline_round")
        details = plan.get("detail_runs", {})
        if not plan.get("parent"):
            return bool(outline and set(plan["parts"]) == set(details))
        parents = [p for p in report["planning"] if p.get("design") == plan["parent"]]
        if len(parents) != 1 or not (details or outline):
            return False
        parent = parents[0]
        if not _inherited(plan, parent):
            return False
        plan = parent


def finish_errors(groups: list[Data], finish: Data, valid: list[Data]) -> list[str]:
    problems = []
    expected = {"zz-cross": "cross_reviewer"}
    for group in groups:
        expected[group["id"] + "-text"] = "part_reviewer"
        if group["figures"]:
            expected[group["id"] + "-figures"] = "figure_reviewer"
    reviews = {r["name"]: r for r in finish.get("reviews", [])}
    for name, role in expected.items():
        if name not in reviews or not any(
            a["role"] == role
            and a["run"] == finish.get("run")
            and a["review"] == fingerprint(reviews[name])
            for a in valid
        ):
            problems.append(f"{name} {role} の仕上げ記録が一致しない")
    return problems


def _book_errors(s: BookServices, design: Data, requirements: Data, rows: list[Data]) -> list[str]:
    problems = []
    if any(a["source"] not in ("claude-agent-sdk", "openai-codex") for a in rows):
        problems.append("代役または由来不明の呼び出しを含む")
    if not design or not requirements or design.get("unresolved") or not current(s, design):
        problems.append("要件・計画が不足または未解決")
    return problems


def _completion_errors(
    s: BookServices, design: Data, valid: list[Data], progress: Progress | None
) -> list[str]:
    problems = []
    finish = read_json(s.paths.finish_report_path, {})
    if not s.finish.completed() or not finish or finish.get("limitations"):
        problems.append("仕上げまたは全体査読が不完全")
    if design:
        problems += finish_errors(groups_of(s.paths, s.files, design), finish, valid)
    return problems + _progress_errors(s, design, progress)


def _progress_errors(s: BookServices, design: Data, progress: Progress | None) -> list[str]:
    problems = []
    pending = [i.id for i in s.revisions.items() if i.status not in ("fixed", "declined")]
    if pending:
        problems.append("未解決の修正 " + ",".join(pending))
    if progress and design and progress.design_version != f"v{design['version']:03d}":
        problems.append("進捗と採用した設計の版が不一致")
    if progress is None or progress.cover.status != "passed":
        problems.append("表紙または進捗の合格記録がない")
    return problems


def _review_errors(s: BookServices, detail: Data, verdict: Data, valid: list[Data]) -> list[str]:
    problems = []
    chapter = detail["chapter_id"]
    required = {"writer", "content_reviewer", "citation_reviewer"}
    for name in sorted(required - {a["role"] for a in valid if a["chapter"] == chapter}):
        problems.append(f"{chapter} {name} の実モデルの記録がない")
    # 実測教材は再構築時に採用した周の両査読を照合する。後の失敗周とは混ぜない。
    if not quality.cases(detail):
        for reviewer in ["content", "citations"]:
            review = s.chapter_rounds.latest_round_file(chapter, reviewer) or {}
            if not review.get("passed") or not review.get("scope") or review.get("limitations"):
                problems.append(f"{chapter} {reviewer} の査読不足")
    elif not final_evidence(chapter, verdict, valid, {i.id: i.pages for i in s.revisions.items()}):
        problems.append(f"{chapter} 実測と査読の実行記録が対応しない")
    return problems


def _chapter_evidence(
    s: BookServices, detail: Data, valid: list[Data], progress: Progress | None
) -> tuple[Data, list[str]]:
    problems = []
    chapter = detail["chapter_id"]
    verdict = read_json(s.paths.write_dir / "accepted" / (chapter + ".json"), {})
    status = (
        next((c.status for c in progress.chapters if c.id == chapter), None) if progress else None
    )
    if status != "passed" or not detail.get("quality_version") or detail.get("unmet"):
        problems.append(f"{chapter} 章の合格記録が不足または要件未達")
    problems.extend(_review_errors(s, detail, verdict, valid))
    record = dict(
        feedback=progress.find(chapter).review_return if progress and status else {},
        status=status,
        accepted=verdict,
        attempts=[
            dict(round=f.parent.name, problems=read_json(f).get("problems", []))
            for f in sorted(s.paths.rounds_dir(chapter).glob("*/quality.json"))
        ],
    )
    return record, problems


def _coverage_errors(design: Data, requirements: Data, chapters: Data) -> list[str]:
    problems = []
    if not any(quality.cases(c) for part in design.get("parts", []) for c in part["chapters"]):
        problems.append("この操作教材の実証に必要なブラウザ実測がない")
    if not chapters:
        problems.append("章の記録がない")
    if (size := re.fullmatch(r"[^0-9]*([0-9]+)\s*章", requirements.get("volume", ""))) and len(
        chapters
    ) != int(size[1]):
        problems.append("指定した分量と異なる")
    return problems


def _rebuild(s: BookServices, chapters: Data) -> list[str]:
    problems = []
    problems += page_problems(s, list(chapters))
    problems += build_site_from_sources(s)
    for chapter, record in chapters.items():
        page = s.paths.page_path(chapter)
        if not page.is_file():
            problems.append(chapter + " 再構築したページがない")
        else:
            record["page_sha256"] = hashlib.sha256(page.read_bytes()).hexdigest()
        record["measurement"] = read_json(s.paths.write_dir / "measurements" / (chapter + ".json"))
    return problems


def verify(root: Path, rows: list[Data]) -> Data:
    """コピー上でだけ再構築。欠けた証跡は実モデルの成功に数えない。"""
    s = replace(open_book(root), renderer=BrowserRenderer(offline=True))
    design = s.plan.latest_design() or {}
    requirements = s.intake.latest() or {}
    valid = successful(rows)
    progress = s.progress.progress()
    problems = _book_errors(s, design, requirements, rows)
    problems.extend(_completion_errors(s, design, valid, progress))
    chapters = {}
    for part in design.get("parts", []):
        for detail in part["chapters"]:
            record, errors = _chapter_evidence(s, detail, valid, progress)
            chapters[detail["chapter_id"]] = record
            problems.extend(errors)
    problems.extend(_coverage_errors(design, requirements, chapters))
    if design:
        problems.extend(_rebuild(s, chapters))
    return dict(
        passed=not problems,
        requirements=fingerprint(requirements),
        design=fingerprint(design),
        outline=fingerprint(design.get("outline")),
        parts={p["part_id"]: fingerprint(p) for p in design.get("parts", [])},
        problems=list(dict.fromkeys(problems)),
        chapters=chapters,
        calls=rows,
    )


def audit(root: Path) -> Data:
    if not (root / "book.json").is_file():
        raise ValueError("検証本を指定してください")
    with TemporaryDirectory() as temp:
        copy = Path(temp) / "book"
        shutil.copytree(
            root,
            copy,
            ignore=shutil.ignore_patterns(
                ".git", "runs", "sessions", "site", "site_preview", "*.lock", "jobs"
            ),
        )
        report = verify(copy, calls(root))
        plans = [
            dict(read_json(path), run=path.parent.name, round=int(path.stem.rsplit("-", 1)[1]))
            for path in sorted((root / "runs").glob("*/quality-plan-*.json"))
            if path.stem.rsplit("-", 1)[1].isdigit()
        ]
        # 同内容の別の成功記録で採用版を代用しない。
        for plan in plans:
            if plan.get("design"):
                frozen = read_json(root / "design" / f"v{plan['version']:03d}.json", {})
                if (
                    not frozen
                    or fingerprint(frozen) != plan["design"]
                    or fingerprint(frozen["outline"]) != plan.get("outline")
                    or {p["part_id"]: fingerprint(p) for p in frozen["parts"]} != plan["parts"]
                ):
                    plan["errors"].append("確定版と検査記録が不一致")
        report["planning"] = plans
        valid = successful(report["calls"])
        if not any(plan_evidence(r, report, valid) for r in plans):
            report["problems"].append("確定要件と対応する計画検査の合格記録がない")
            report["passed"] = False
        return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--new", type=Path, help="存在しない検証用フォルダ。実モデルを利用する")
    group.add_argument("--audit", type=Path, help="停止中の検証本。SDK 呼び出しなし")
    parser.add_argument("--requirements", type=Path, help="別題材の要件書 JSON")
    args = parser.parse_args()
    configure_span_files()
    if args.audit and args.requirements:
        parser.error("要件は新規作成時のみ")
    root = args.audit or asyncio.run(
        generate(
            args.new.resolve(), read_json(args.requirements) if args.requirements else REQUIREMENTS
        )
    )
    report = audit(root.resolve())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
