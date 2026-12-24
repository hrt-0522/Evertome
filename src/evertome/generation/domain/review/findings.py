"""査読の担当と対象。旧データの接頭辞を解釈するのはこの境界だけ。"""

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

Data = dict[str, Any]
Owner = Literal["writer", "outline", "detail", "assembly"]
TARGETS = {
    "writer": "manuscript",
    "outline": "outline",
    "detail": "chapter_design",
    "assembly": "page",
}
PLANNERS = {"outline", "detail"}
PREFIX = re.compile(r"^(?:ch[0-9]+：)?(?:教材 ch[0-9]+ (?:learn-[0-9-]+ )?)?")
LABELS = re.compile(r"^(?:【(?:組立|設計|全体|構成|本文|原稿)】\s*)+")
GLOBAL = re.compile(r"^(?:全体規約|全体構成|本全体|構成[：:]|outline\b)")
GLOBAL_LOCATION = re.compile(r"^(?:本全体|全体|構成|目次|outline)(?:$|[：:、\s])")


class Assignment(BaseModel, extra="forbid"):
    owner: Owner = Field(
        description="原稿 writer、全体構成 outline、章詳細 detail、完成ページの組立 assembly"
    )
    chapter: str = Field(
        default="",
        pattern=r"^(?:ch[0-9]{2}|front|index|app[A-Z])?$",
        description="対象ページのID。単章なら省略可",
    )


def legacy_roles(problem: str, location: str = "") -> set[str]:
    text = PREFIX.sub("", problem.strip())
    match = LABELS.match(text)
    if not match:
        return {"writer"}
    tags = match[0]
    roles = set()
    if "【組立】" in tags:
        roles.add("assembly")
    if "【設計】" in tags:
        global_plan = _global(tags, text[match.end() :], location)
        roles.add("outline" if global_plan else "detail")
    if "【本文】" in tags or "【原稿】" in tags:
        roles.add("writer")
    return roles or {"writer"}


def _global(tags: str, body: str, location: str) -> bool:
    return bool(
        "【全体】" in tags
        or "【構成】" in tags
        or GLOBAL.match(body)
        or GLOBAL_LOCATION.match(location.strip())
    )


def assignments(e: Data) -> list[Data]:
    if e.get("assignments"):
        return e["assignments"]
    if e.get("target") and e.get("owner"):
        return [dict(owner=e["owner"], chapter=e.get("chapter", ""))]
    roles = legacy_roles(e["problem"], e.get("location", ""))
    if e.get("owner"):
        if roles == {"writer"}:
            roles.clear()
        roles.add(e["owner"])
    return [dict(owner=r, chapter="") for r in sorted(roles)]


def findings(review: Data, name: str) -> list[Data]:
    return [
        dict(
            e,
            review=name,
            owner=a["owner"],
            chapter=a.get("chapter", ""),
            target=TARGETS[a["owner"]],
        )
        for e in review.get("errors", [])
        for a in assignments(e)
    ]


def machine_findings(messages: list[str], chapter: str = "") -> list[Data]:
    return [
        dict(
            problem=msg,
            location=chapter or msg.partition("：")[0],
            reason="機械検査",
            fix="検査結果を確認",
            owner=role,
            review="machine",
            target=TARGETS[role],
            chapter=chapter or (msg.partition("：")[0] if re.match(r"^ch\d+：", msg) else ""),
        )
        for msg in messages
        for role in sorted(legacy_roles(msg))
        if role != "writer"
    ]


def describe(e: Data) -> str:
    return f"{e['problem']}（{e['location']}、根拠：{e['reason']}）{e['fix']}"


def addressed(e: Data, chapter: str, pages: list[str]) -> bool:
    if e.get("chapter"):
        return e["chapter"] == chapter
    return len(pages) == 1 or bool(
        re.search(
            rf"(?<![a-z0-9]){chapter}(?![a-z0-9])|^(?:第)?{int(chapter[2:])}(?:[.]|章)",
            e["location"],
        )
    )


def unique(issues: list[Data]) -> list[Data]:
    """同じ担当・箇所・問題の最新の根拠を使い、過去の原本は周の記録に残す。"""
    by_key = {}
    for e in issues:
        text = LABELS.sub("", PREFIX.sub("", e["problem"].strip())) or e["problem"]
        key = (e.get("chapter"), e["owner"], e["location"], text, e.get("revision"))
        by_key[key] = e
    return list(by_key.values())
