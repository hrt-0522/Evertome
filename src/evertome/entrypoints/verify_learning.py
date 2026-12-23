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
from evertome.generation.application.app import REVISE_GRAPH, has_revision_work, next_graph
from evertome.generation.application.books import commit_requirements, intake
from evertome.generation.application.checks import page_problems
from evertome.generation.application.site import quality
from evertome.generation.application.site.rebuild import build_site_from_sources
from evertome.generation.domain.evidence import fingerprint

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
        for _ in range(6):
            graph = next_graph(services)
            if graph == REVISE_GRAPH and not has_revision_work(services):
                break
            runner = make_runner(book_app(book.root, graph), simulate=False)
            result = await runner.start(graph, {})
            if result.outcome not in ("planned", "written", "finished", "fixed"):
                break
            if graph != REVISE_GRAPH and next_graph(services) == graph:
                break
    return book.root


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
                        chapter=a.get("graphloop.context.chapter_id"),
                        revision=a.get("graphloop.context.revision_id"),
                        attempt=a.get("graphloop.context.attempt"),
                        round=a.get("graphloop.context.round"),
                        outcome=a.get("graphloop.outcome"),
                        validation=a.get("evertome.agent.validation"),
                        input=a.get("evertome.agent.input_sha256"),
                        output=a.get("evertome.agent.output_sha256"),
                    )
                )
    return rows


def verify(root: Path, rows: list[Data]) -> Data:
    """コピー上でだけ再構築。欠けた証跡は実モデルの成功に数えない。"""
    s = replace(open_book(root), renderer=BrowserRenderer(offline=True))
    design = s.plan.latest_design() or {}
    requirements = s.intake.latest() or {}
    problems = []
    roles = {
        "planner_outline",
        "planner_detail",
        "plan_reviewer",
        "part_reviewer",
        "figure_reviewer",
        "cross_reviewer",
    }
    valid = [
        a
        for a in rows
        if a["source"] in ("claude-agent-sdk", "openai-codex")
        and a["model"]
        and a["input"]
        and a["output"]
        and a["outcome"] in ("done", "passed")
    ]
    if any(a["source"] not in ("claude-agent-sdk", "openai-codex") for a in rows):
        problems.append("代役または由来不明の呼び出しを含む")
    for role in sorted(roles - {a["role"] for a in valid}):
        problems.append(f"{role} の実モデルの成功記録がない")
    if not design or not requirements or design.get("unresolved"):
        problems.append("要件・計画が不足または未解決")
    progress = s.progress.progress()
    finish = read_json(s.paths.finish_report_path, {})
    if not s.finish.completed() or not finish or finish.get("limitations"):
        problems.append("仕上げまたは全体査読が不完全")
    pending = [i.id for i in s.revisions.items() if i.status not in ("fixed", "declined")]
    if pending:
        problems.append("未解決の修正 " + ",".join(pending))
    if progress is None or progress.cover.status != "passed":
        problems.append("表紙または進捗の合格記録がない")
    chapters = {}
    for part in design.get("parts", []):
        for detail in part["chapters"]:
            chapter = detail["chapter_id"]
            verdict = read_json(s.paths.write_dir / "accepted" / (chapter + ".json"), {})
            status = (
                next((c.status for c in progress.chapters if c.id == chapter), None)
                if progress
                else None
            )
            if status != "passed" or not detail.get("quality_version") or detail.get("unmet"):
                problems.append(f"{chapter} 章の合格記録が不足または要件未達")
            required = {"writer", "content_reviewer", "citation_reviewer"}
            for name in sorted(required - {a["role"] for a in valid if a["chapter"] == chapter}):
                problems.append(f"{chapter} {name} の実モデルの記録がない")
            for reviewer in ["content", "citations"]:
                review = s.chapter_rounds.latest_round_file(chapter, reviewer) or {}
                if not review.get("passed") or not review.get("scope") or review.get("limitations"):
                    problems.append(f"{chapter} {reviewer} の査読不足")
            if quality.cases(detail) and not any(
                a["run"] == verdict.get("run")
                and a["role"] in ("content_reviewer", "revision_content_reviewer")
                and a["chapter"] == (verdict.get("revision") or chapter)
                and a["attempt"] == verdict.get("attempt")
                and a["round"] == verdict.get("round")
                for a in valid
            ):
                problems.append(f"{chapter} 実測と査読の実行記録が対応しない")
            chapters[chapter] = dict(
                status=status,
                accepted=verdict,
                attempts=[
                    dict(round=f.parent.name, problems=read_json(f).get("problems", []))
                    for f in sorted(s.paths.rounds_dir(chapter).glob("*/quality.json"))
                ],
            )
    if not any(quality.cases(c) for part in design.get("parts", []) for c in part["chapters"]):
        problems.append("この操作教材の実証に必要なブラウザ実測がない")
    if not chapters:
        problems.append("章の記録がない")
    if (size := re.fullmatch(r"[^0-9]*([0-9]+)\s*章", requirements.get("volume", ""))) and len(
        chapters
    ) != int(size[1]):
        problems.append("指定した分量と異なる")
    if design:
        problems += page_problems(s, list(chapters))
        problems += build_site_from_sources(s)
        for chapter, record in chapters.items():
            page = s.paths.page_path(chapter)
            if not page.is_file():
                problems.append(chapter + " 再構築したページがない")
            else:
                record["page_sha256"] = hashlib.sha256(page.read_bytes()).hexdigest()
            record["measurement"] = read_json(
                s.paths.write_dir / "measurements" / (chapter + ".json")
            )
    return dict(
        passed=not problems,
        requirements=fingerprint(requirements),
        design=fingerprint(design),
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
        plans = [read_json(path) for path in sorted((root / "runs").glob("*/quality-plan-*.json"))]
        report["planning"] = plans
        if not any(
            r["requirements"] == report["requirements"]
            and r["parts"] == report["parts"]
            and not r["errors"]
            for r in plans
        ):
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
