"""査読原本から担当別の指摘を作る。進捗の表示用メモは判定に使わない。"""

import re
from typing import Any

from evertome.common.files import digest, file_stamps, read_json
from evertome.generation.application.services import BookServices
from evertome.generation.domain.book import ChapterProgress
from evertome.generation.domain.evidence import fingerprint

Data = dict[str, Any]
MAX_RETURNS = 2


def owner(problem: str, location: str = "") -> str:
    text = re.sub(r"^教材 ch[0-9]+ (?:learn-[0-9-]+ )?", "", problem.strip())
    if text.startswith("【組立】"):
        return "assembly"
    if text.startswith("【設計】"):
        if re.match(
            r"【設計】\s*(?:【全体】|【構成】|全体構成|本全体|構成[：:]|outline\b)", text
        ) or re.match(r"^(?:本全体|全体|構成|目次|outline)(?:$|[：:、\s])", location.strip()):
            return "outline"
        return "detail"
    return "writer"


def findings(review: Data, name: str) -> list[Data]:
    return [
        dict(e, review=name, owner=owner(e["problem"], e["location"]))
        for e in review.get("errors", [])
    ]


def describe(e: Data) -> str:
    return f"{e['problem']}（{e['location']}、根拠：{e['reason']}）{e['fix']}"


def stamp(s: BookServices, chapter: str) -> str:
    return digest(file_stamps(s.files.chapter_materials(chapter)))


def stopped(s: BookServices) -> bool:
    return (
        s.paths.stop_file.exists()
        or read_json(s.paths.control_path, {}).get("desired") == "stopped"
    )


def current(s: BookServices, design: Data) -> bool:
    versions = s.intake.versions()
    return bool(versions and versions[-1].number == design.get("requirements_version"))


def remember(s: BookServices, ch: ChapterProgress, ctx: Data) -> None:
    design = s.plan.latest_design() or {}
    issues = ctx.get("review_issues", [])
    prior = ch.review_return
    ch.review_return = dict(
        issues=issues,
        history=prior.get("history", []),
        materials=ctx.get("materials_digest"),
        design=fingerprint(design),
        requirements=fingerprint(ctx.get("requirements")),
        state="pending"
        if len(prior.get("history", [])) < MAX_RETURNS
        and any(e["owner"] in ("detail", "outline") for e in issues)
        else "held",
    )


def unchanged(s: BookServices, ch: ChapterProgress, design: Data) -> bool:
    r = ch.review_return
    return bool(
        r
        and current(s, design)
        and r["design"] == fingerprint(design)
        and r["requirements"] == fingerprint(s.intake.latest())
        and r["materials"] == stamp(s, ch.id)
    )


def pending(s: BookServices, design: Data) -> dict[str, Data]:
    if not design or s.finish.completed() or design.get("unresolved"):
        return {}
    progress = s.progress.progress()
    if not progress or progress.design_version != f"v{design['version']:03d}":
        return {}
    return {
        ch.id: ch.review_return
        for ch in progress.chapters
        if ch.status == "needs_human"
        and ch.review_return.get("state") == "pending"
        and len(ch.review_return["history"]) < MAX_RETURNS
        and unchanged(s, ch, design)
    }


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
        for e in r["issues"]
        if e["owner"] in ("outline", "detail")
    ]


def protected(s: BookServices, ch: ChapterProgress, design: Data) -> bool:
    """自動改稿は、原稿で直せて検査時のままの章に限る。"""
    r = ch.review_return
    return bool(
        r
        and ch.status == "needs_human"
        and (any(e["owner"] != "writer" for e in r["issues"]) or not unchanged(s, ch, design))
    )
