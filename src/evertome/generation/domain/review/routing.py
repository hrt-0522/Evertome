"""執筆・改稿に共通の判断。現在の検査結果だけを受け取り、保存先を知らない。"""

from dataclasses import dataclass
from typing import Literal

from .findings import PLANNERS, Data, findings, legacy_roles, unique

MAX_RETURNS = 2


@dataclass(frozen=True)
class Decision:
    action: Literal["replan", "rewrite", "recheck", "hold", "pass"]
    blocked: bool
    limit: bool = False


def decide(issues: list[Data], problems: list[str], returns: int = 0) -> Decision:
    owners = {e["owner"] for e in issues if not e.get("revision")}
    if owners & PLANNERS:
        if returns >= MAX_RETURNS:
            return Decision("hold", True, True)
        return Decision("replan", True)
    if "assembly" in owners:
        return Decision("rewrite" if "writer" in owners else "hold", True)
    if any(p.startswith("【査読】") for p in problems):
        return Decision("recheck", True)
    if _unresolved(issues, problems):
        return Decision("hold", True)
    return Decision("rewrite" if issues or problems else "pass", False)


def _unresolved(issues: list[Data], problems: list[str]) -> bool:
    return any(p.startswith("教材 計画の未解決 ") for p in problems) or (
        not issues and any(legacy_roles(p) != {"writer"} for p in problems)
    )


def decision(ctx: Data) -> Decision:
    return decide(
        restore(ctx.get("review_issues", [])),
        ctx.get("gate_problems", []),
        ctx.get("plan_returns", 0),
    )


def assembly(issues: list[Data]) -> list[Data]:
    return [e for e in restore(issues) if e["owner"] == "assembly"]


def active(previous: list[Data], current: list[Data], pages: list[str], source: Data) -> list[Data]:
    """過去の組立障害は原稿の再査読だけでは解消しない。版と試行は発生時の値を保つ。"""
    old = assembly(previous)
    default = pages[0] if len(pages) == 1 else ""
    return unique(
        [dict(e, chapter=e.get("chapter") or default) for e in old]
        + [dict(e, chapter=e.get("chapter") or default, source=source) for e in current]
    )


def restore(issues: list[Data]) -> list[Data]:
    """旧チェックポイントでは複合タグの最初の担当しか保存していない。"""
    return unique(
        [
            out
            for e in issues
            for out in (
                [e]
                if e.get("target") or e.get("revision")
                else findings({"errors": [e]}, e.get("review", "legacy"))
            )
        ]
    )


def planning_errors(design: Data, tickets: dict[str, Data]) -> list[Data]:
    owners = {c["chapter_id"]: p["part_id"] for p in design["parts"] for c in p["chapters"]}
    return [
        dict(
            target="outline" if e["owner"] == "outline" else owners[chapter],
            location=f"{chapter} {e['location']}",
            problem=e["problem"],
            reason=e["reason"],
            fix=e["fix"],
        )
        for chapter, r in tickets.items()
        for e in restore(r["issues"])
        if e["owner"] in PLANNERS
    ]
