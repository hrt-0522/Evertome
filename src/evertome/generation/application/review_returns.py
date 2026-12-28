"""査読原本から担当別の指摘を作る。進捗の表示用メモは判定に使わない。"""

import re
from typing import Any

from evertome.common.files import digest, file_stamps, now_iso, read_json
from evertome.generation.application.services import BookServices
from evertome.generation.application.site import quality
from evertome.generation.domain.book import ChapterProgress
from evertome.generation.domain.evidence import fingerprint
from evertome.generation.domain.node_notes import put_note
from evertome.generation.domain.revisions import RevisionItem, touch

Data = dict[str, Any]
MAX_RETURNS = 2


def owner(problem: str, location: str = "") -> str:
    text = re.sub(r"^ch[0-9]+：", "", problem.strip())
    text = re.sub(r"^教材 ch[0-9]+ (?:learn-[0-9-]+ )?", "", text)
    if text.startswith("【組立】"):
        return "assembly"
    if text.startswith("【設計】"):
        if re.match(
            r"【設計】\s*(?:【全体】|【構成】|全体規約|全体構成|本全体|構成[：:]|outline\b)", text
        ) or re.match(r"^(?:本全体|全体|構成|目次|outline)(?:$|[：:、\s])", location.strip()):
            return "outline"
        return "detail"
    return "writer"


def findings(review: Data, name: str) -> list[Data]:
    return [
        dict(e, review=name, owner=owner(e["problem"], e["location"]))
        for e in review.get("errors", [])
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
        )
        for msg in messages
        if (role := owner(msg)) != "writer"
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
        issues=issues
        + [e for e in prior.get("issues", []) if e.get("revision") and e not in issues],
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
        and all(
            any(matches(e, item) for item in s.revisions.items())
            for e in r.get("issues", [])
            if e.get("revision")
        )
        and current(s, design)
        and r["design"] == fingerprint(design)
        and r["requirements"] == fingerprint(s.intake.latest())
        and r["materials"] == stamp(s, ch.id)
    )


def pending(s: BookServices, design: Data) -> dict[str, Data]:
    if not design or design.get("unresolved"):
        return {}
    progress = s.progress.progress()
    if not progress or progress.design_version != f"v{design['version']:03d}":
        return {}
    return {
        ch.id: ch.review_return
        for ch in progress.chapters
        if ch.status == "needs_human"
        and (not s.finish.completed() or ch.review_return.get("revision"))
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


def awaiting_plan(ch: ChapterProgress) -> bool:
    """機械検査で執筆前に止めた章。旧版の保留も認識する。"""
    return (
        ch.status == "needs_human"
        and not ch.attempts
        and (ch.note_values.get("plan_hold") is True or ch.note.startswith("教材 計画の未解決 "))
    )


def held_pages(s: BookServices) -> set[str]:
    progress = s.progress.progress()
    if not progress:
        return set()
    return {
        ch.id
        for ch in [*progress.chapters, progress.cover]
        if ch.status == "needs_human" and (ch.review_return or awaiting_plan(ch))
    }


def recover_revision(s: BookServices, ctx: Data) -> None:
    """復元済みの章を基準にする。複数ページの指摘を無関係な章に複写しない。"""
    issues = ctx.get("review_issues", [])
    if not any(e["owner"] != "writer" for e in issues):
        return
    with s.lock.hold():
        progress = s.progress.progress()
        if not progress or progress.design_version != ctx["design_version"]:
            return
        for ch in progress.chapters:
            if ch.id not in ctx["pages"] or awaiting_plan(ch):
                continue
            relevant = [
                e
                for e in issues
                if len(ctx["pages"]) == 1
                or ch.id in e["location"]
                or re.match(rf"^(?:第)?{int(ch.id[2:])}(?:[.]|章)", e["location"])
            ]
            if not any(e["owner"] != "writer" for e in relevant):
                continue
            prior = ch.review_return.get("issues", [])
            ch.status = "needs_human"
            put_note(ch, "；".join(map(describe, relevant)))
            if len(ctx["pages"]) == 1:
                item = s.revisions.find(ctx["revision_id"])
                relevant.append(
                    dict(
                        owner="writer",
                        review="revision",
                        location=item.id,
                        problem=item.problem,
                        reason="元の修正項目",
                        fix=item.request,
                        revision=item.id,
                        stamp=fingerprint(item.model_dump()),
                    )
                )
            remember(
                s,
                ch,
                dict(
                    ctx,
                    review_issues=prior + [e for e in relevant if e not in prior],
                    materials_digest=stamp(s, ch.id),
                ),
            )
            ch.review_return["revision"] = ctx["revision_id"]
        s.progress.save_progress(progress)


def protected(s: BookServices, ch: ChapterProgress, design: Data) -> bool:
    """自動改稿は、原稿で直せて検査時のままの章に限る。"""
    if awaiting_plan(ch) and quality.gaps(design, ch.id):
        return True
    r = ch.review_return
    return bool(
        r
        and ch.status == "needs_human"
        and (any(e["owner"] != "writer" for e in r["issues"]) or not unchanged(s, ch, design))
    )


def matches(e: Data, item: RevisionItem) -> bool:
    return (
        item.id == e.get("revision")
        and item.status == "needs_human"
        and fingerprint(item.model_dump()) == e["stamp"]
    )


def resolve_revision(s: BookServices, ch: ChapterProgress) -> None:
    """両査読で元依頼の解消を確認した章だけ、手修正のない依頼を閉じる。"""
    for e in ch.review_return.get("issues", []):
        if not e.get("revision"):
            continue
        items = s.revisions.items()
        for item in items:
            if matches(e, item):
                item.status = "fixed"
                touch(item, "直した", "再計画後に章全体と修正依頼を再検査", now=now_iso())
                s.revisions.save(items)
