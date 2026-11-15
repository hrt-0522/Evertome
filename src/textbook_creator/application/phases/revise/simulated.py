"""--simulate のときの直すループの役の出力（利用枠を使わずにグラフを通す）。

- 振り分け役：問題に「著者が決める」とある項目は ask、ほかは fix（頼み方を書き直す）

- 直す役：出典のキーの食い違いの項目なら、直すページの URL を最初のページにそろえる。
  それ以外は、最初のページの本文の最後に 1 段落足したことにする
- 内容の検査：頼み方に「直らない」とある項目だけ、直っていないと返す（要確認の経路を通すため）
- 出典の検査：いつも通す
"""

import re
from pathlib import Path
from typing import Any

from textbook_creator.application.loops import SimulatedRequest
from textbook_creator.application.phases.revise.schemas import (
    FIXER_REPORT,
    JUDGE_REPORT,
    REVISION_CITATION_REVIEW,
    REVISION_CONTENT_REVIEW,
)
from textbook_creator.application.services import BookServices
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.revisions import RevisionItem

KEY_IN_PROBLEM = re.compile(r"出典のキー (\S+) が")


def item_in(
    options: SimulatedRequest, prompt: str, services: BookServices
) -> tuple[BookPaths, RevisionItem]:
    paths = BookPaths(Path(options.cwd or "."))
    match = re.search(r"修正項目：(r\d{4})", prompt)
    assert match, "指示に修正項目の ID がない"
    return paths, services.revisions.find(match.group(1))


def align_key(paths: BookPaths, key: str, pages: list[str]) -> None:
    """そのキーの行の URL を、最初のページのものにそろえる。"""
    first_url = None
    for page in pages:
        path = paths.references_path(page)
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        for index, line in enumerate(lines):
            fields = line.rstrip("\n").split("\t")
            if fields[0] != key:
                continue
            if first_url is None:
                first_url = fields[3]
            fields[3] = first_url
            lines[index] = "\t".join(fields) + "\n"
        path.write_text("".join(lines), encoding="utf-8")


def fixer(options: SimulatedRequest, prompt: str, services: BookServices) -> dict[str, Any]:
    paths, item = item_in(options, prompt, services)
    key = KEY_IN_PROBLEM.search(item.problem)
    candidates: list[dict[str, Any]] = []  # 出典のキーをそろえただけのときは、台帳の候補を出さない
    if key:
        align_key(paths, key.group(1), item.pages)
        summary = f"{item.id}：出典のキー {key.group(1)} の URL をそろえた（作り物）"
    else:
        draft = paths.draft_path(item.pages[0])
        draft.write_text(
            draft.read_text(encoding="utf-8")
            + f"<p>修正項目 {item.id} を直した段落（作り物）。</p>\n",
            encoding="utf-8",
        )
        summary = f"{item.id}：{item.pages[0]} に段落を足した（作り物）"
        candidates = [
            {
                "kind": "表記",
                "subject": f"{item.id} で決めた書き方（作り物）",
                "value": "直した段落",
                "avoid": [],
                "basis": "修正項目の直し（作り物）",
            }
        ]
    return {
        "summary": summary,
        "decisions": [],
        "ledger_candidates": candidates,
        "plan_problems": [],
    }


def judge(options: SimulatedRequest, prompt: str, services: BookServices) -> dict[str, Any]:
    store = services.revisions
    judgments = []
    for item_id in re.findall(r"^### (r\d{4})（", prompt, flags=re.MULTILINE):
        item = store.find(item_id)
        if "著者が決める" in item.problem:
            judgments.append(
                {
                    "item_id": item_id,
                    "decision": "ask",
                    "reason": "本の方針に関わる（作り物）",
                    "ask": "どちらにそろえますか（作り物）",
                }
            )
        else:
            judgments.append(
                {
                    "item_id": item_id,
                    "decision": "fix",
                    "reason": "原稿で正しいほうが分かった（作り物）",
                    "request": f"{item.pages[0]} を本文に合わせて直す（作り物）",
                }
            )
    return {"judgments": judgments}


def review(resolved: bool, scope: str) -> dict[str, Any]:
    return {
        "scope": scope,
        "errors": [],
        "improvements": [],
        "limitations": "",
        "item_resolved": resolved,
        "item_note": "直っていた（作り物）" if resolved else "まだ直っていない（作り物）",
    }


def content_review(
    options: SimulatedRequest, prompt: str, services: BookServices
) -> dict[str, Any]:
    _, item = item_in(options, prompt, services)
    return review("直らない" not in item.request, "修正項目と差分")


def citation_review(
    options: SimulatedRequest, prompt: str, services: BookServices
) -> dict[str, Any]:
    return review(True, "差分の出典")


RESPONDERS = {
    JUDGE_REPORT: judge,
    FIXER_REPORT: fixer,
    REVISION_CONTENT_REVIEW: content_review,
    REVISION_CITATION_REVIEW: citation_review,
}
