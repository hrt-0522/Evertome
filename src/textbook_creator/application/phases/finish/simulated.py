"""--simulate のときの仕上げの役の出力（利用枠を使わずにグラフを通す）。

- 部ごとの一貫性レビュー：最初の部で、表記の指摘を 1 件と、台帳の決めごとを 1 件返す
- 図のレビュー：指摘なし
- 全体を照らすレビュー：章をまたぐ食い違いを 1 件返す（人が判断する指摘の経路を通すため）
- 仕上げエージェント：指摘の最初のページの本文の最後に 1 段落足したことにする
"""

import json
import re
from pathlib import Path
from typing import Any

from textbook_creator.application.loops import SimulatedRequest
from textbook_creator.application.phases.finish.schemas import (
    CROSS_REVIEW,
    FIGURE_REVIEW,
    FINISHER_REPORT,
    PART_REVIEW,
)
from textbook_creator.application.services import BookServices
from textbook_creator.domain.layout import BookPaths


def chapters_in(prompt: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"(ch\d{2})", prompt)))


def part_review(options: SimulatedRequest, prompt: str, services: BookServices) -> dict[str, Any]:
    # 読む単位の最初のページ（表紙と付録の単位は index か付録から始まる。#80）
    chapters = re.findall(r"(ch\d{2}|index|app[A-Z])", prompt.split("## 指摘の種類")[0])
    first = chapters[0] if chapters else "ch01"
    findings = []
    candidates = []
    if first == "ch01":
        findings.append(
            {
                "kind": "表記",
                "pages": ["ch01"],
                "location": "1.1",
                "problem": "「パイプライン」と「パイプ・ライン」が混ざっている",
                "fix": "「パイプライン」にそろえる",
            }
        )
        candidates.append(
            {
                "kind": "用語",
                "subject": "作り物の用語",
                "value": "仕上げで決めた書き方",
                "avoid": [],
                "basis": "作り物の根拠",
            }
        )
    return {
        "summary": "作り物の所見",
        "findings": findings,
        "part_summary": [f"{chapter}：作り物の主張" for chapter in chapters],
        "ledger_candidates": candidates,
        "limitations": "",
    }


def figure_review(options: SimulatedRequest, prompt: str, services: BookServices) -> dict[str, Any]:
    return {"summary": "図はそろっている（作り物）", "findings": [], "limitations": ""}


def cross_review(options: SimulatedRequest, prompt: str, services: BookServices) -> dict[str, Any]:
    return {
        "summary": "部をまたぐ食い違いが 1 件（作り物）",
        "findings": [
            {
                "kind": "食い違い",
                "pages": ["ch01", "ch02"],
                "location": "1.1 と 2.1",
                "problem": "同じ用語の定義が章で違う（作り物）",
                "fix": "どちらかの定義にそろえる",
            }
        ],
        "limitations": "",
    }


def finisher(options: SimulatedRequest, prompt: str, services: BookServices) -> dict[str, Any]:
    paths = BookPaths(Path(options.cwd or "."))
    block = prompt.split("```json\n", 1)[1].split("\n```", 1)[0]
    findings = json.loads(block)
    results = []
    for finding in findings:
        draft = paths.draft_path(finding["pages"][0])
        draft.write_text(
            draft.read_text(encoding="utf-8") + "<p>仕上げで表記をそろえた段落（作り物）。</p>\n",
            encoding="utf-8",
        )
        results.append({"finding": finding["番号"], "done": True, "note": "そろえた（作り物）"})
    return {"summary": f"{len(results)} 件を直した（作り物）", "results": results}


RESPONDERS = {
    PART_REVIEW: part_review,
    FIGURE_REVIEW: figure_review,
    CROSS_REVIEW: cross_review,
    FINISHER_REPORT: finisher,
}
