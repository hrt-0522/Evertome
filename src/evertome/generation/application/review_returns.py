"""査読原本から担当別の指摘を作る。進捗の表示用メモは判定に使わない。"""

import hashlib
import re
from pathlib import Path
from typing import Any

from evertome.common.files import digest, file_stamps, now_iso, read_json
from evertome.generation.application.services import BookServices
from evertome.generation.application.site import quality
from evertome.generation.domain.book import ChapterProgress
from evertome.generation.domain.evidence import fingerprint
from evertome.generation.domain.node_notes import put_note
from evertome.generation.domain.revisions import RevisionItem, is_chapter, touch

Data = dict[str, Any]
MAX_RETURNS = 2


def tool_digest() -> str:
    """本を作って検査するコード（指示・部品・検査）の指紋。"""
    root = Path(__file__).resolve().parents[1]
    found = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.suffix in (".py", ".js", ".css"):
            found.update(path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes())
    return found.hexdigest()


# 動いているコードの指紋。あとから道具のファイルが入れ替わっても変わらないよう、読み込み時に取る
TOOL = tool_digest()


# 本全体の決まりか、それを写した台帳への指摘
RULES = re.compile(r"台帳|conventions|全体規約|(?:本全体|全体)の決まり")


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


def marked(e: Data) -> Data:
    """場所の欄に書かれた担当の印を、問題の先頭に移す。印が落ちると、直せない担当に回る。"""
    marks = re.findall(r"【(?:設計|全体|構成|組立)】", e["location"])
    if not marks or e["problem"].lstrip().startswith(("【設計】", "【組立】")):
        return e
    place = re.sub(r"【(?:設計|全体|構成|組立)】", "", e["location"]).strip()
    return dict(e, problem="".join(marks) + e["problem"], location=place)


def findings(review: Data, name: str) -> list[Data]:
    return [
        dict(e, review=name, owner=owner(e["problem"], e["location"]))
        for e in map(marked, review.get("errors", []))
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


def assembly_findings(ctx: Data) -> list[Data]:
    """検査役が前に出した【組立】の指摘。機械の検査は毎周やり直すので、前の結果は使わない。"""
    found: list[Data] = []
    for e in [*ctx.get("returned", []), *ctx.get("review_issues", [])]:
        if e["owner"] == "assembly" and e.get("review") != "machine" and e not in found:
            found.append(e)
    return found


def assembly_id(e: Data) -> str:
    return "組立-" + fingerprint([e["problem"], e["location"]])[:8]


def confirmed_ids(checks: list[Data], keys: set[str]) -> set[str]:
    """直ったと根拠つきで答えた ID。番号のあとに説明が続いていても、その ID への答えとみなす。"""
    answers = [
        check["previous_error"]
        for check in checks
        if check.get("fixed") and check.get("note", "").strip()
    ]
    return {
        key
        for key in keys
        if any(re.match(rf"\W*{re.escape(key)}(?![0-9A-Za-z])", answer) for answer in answers)
    }


def remaining_assembly(ctx: Data, review: Data) -> list[Data]:
    """いまのページで直ったと、検査役が根拠つきで答えていない【組立】の指摘。"""
    found = {assembly_id(e): e for e in assembly_findings(ctx)}
    fixed = confirmed_ids(review.get("previous_error_checks", []), set(found))
    return [e for key, e in found.items() if key not in fixed]


def describe(e: Data) -> str:
    return f"{e['problem']}（{e['location']}、根拠：{e['reason']}）{e['fix']}"


def stamp(s: BookServices, chapter: str) -> str:
    return digest(file_stamps(s.files.chapter_materials(chapter)))


def follow_materials(s: BookServices, pages: list[str]) -> None:
    """道具が原稿を戻した・直したあと、止まっている章の指紋を取り直す。人の手直しと取り違えない。"""
    with s.lock.hold():
        progress = s.progress.progress()
        held = [
            ch
            for ch in (progress.pages() if progress else [])
            if ch.id in pages and ch.status == "needs_human" and ch.review_return
        ]
        for ch in held:
            ch.review_return["materials"] = stamp(s, ch.id)
        if progress and held:
            s.progress.save_progress(progress)


def same_as_snapshot(s: BookServices, chapter: str) -> bool:
    """いまの材料が、道具が取った「書く前の写し」のどれかと、中身まで同じか。"""
    now: dict[Path, bytes] = {}
    for path in s.files.chapter_materials(chapter):
        for file in [path] if path.is_file() else path.rglob("*"):
            if file.is_file():
                now[file.relative_to(s.paths.root)] = file.read_bytes()
    return bool(now) and any(
        now == {f.relative_to(copy): f.read_bytes() for f in copy.rglob("*") if f.is_file()}
        for copy in s.paths.rounds_dir(chapter).glob("*/before")
    )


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
        tool=TOOL,
        # 台帳を合わせて検査し直しても残った指摘は、台帳のせいではない。上限に関わらず 1 回戻す
        granted=bool(prior.get("ledger_followed")),
        state="held",
    )
    if for_planner(ch.review_return) and allowed(ch.review_return):
        ch.review_return["state"] = "pending"


def allowed(ticket: Data) -> bool:
    return len(ticket["history"]) < MAX_RETURNS or bool(ticket.get("granted"))


def unchanged(s: BookServices, ch: ChapterProgress, design: Data) -> bool:
    return ch.review_return.get("design") == fingerprint(design) and untouched(s, ch, design)


def untouched(s: BookServices, ch: ChapterProgress, design: Data) -> bool:
    """要件・原稿・元の依頼が、章を止めたときのままか（設計のほかの章が変わったかは見ない）。

    道具が書く前の写しに戻した原稿も、止めたときのままとみなす（指紋を取り直さなかった前の記録）。
    """
    r = ch.review_return
    return bool(
        r
        and all(
            any(matches(e, item) for item in s.revisions.items())
            for e in r.get("issues", [])
            if e.get("revision")
        )
        and current(s, design)
        and r["requirements"] == fingerprint(s.intake.latest())
        and (r["materials"] == stamp(s, ch.id) or same_as_snapshot(s, ch.id))
    )


def held_by_ledger(s: BookServices, ch: ChapterProgress, design: Data) -> bool:
    """設計はもう直っていて、台帳だけが古いために止まった章か。計画に戻しても直す所がない。"""
    issues = [e for e in ch.review_return.get("issues", []) if e["owner"] in ("detail", "outline")]
    return (
        ch.status == "needs_human"
        and bool(issues)
        and all(RULES.search(f"{e['location']} {e['problem']}") for e in issues)
        and untouched(s, ch, design)
        and s.ledger.behind(design["outline"])
    )


def held_by_tool(s: BookServices, ch: ChapterProgress, design: Data) -> bool:
    """道具が変わったので検査し直す章か。設計に戻す指摘がなく、止めたときのままの章だけ。"""
    r = ch.review_return
    # 付録と表紙の設計はプログラムが作る。計画に戻す先がないので、指摘の担当に関わらず検査し直す
    chapter = is_chapter(ch.id)
    return not (
        ch.status != "needs_human"
        or not r
        or (chapter and r.get("state") != "held")
        or r.get("tool") == TOOL
        or r.get("revision")
        or (chapter and for_planner(r))
        or not untouched(s, ch, design)
    )


def rejudgeable(
    s: BookServices, design: Data, after_finish: bool = False, judged_by: str = ""
) -> bool:
    """計画に戻さずに、もう一度検査すればよい章が残っているか。

    judged_by の実行が検査したばかりの章は数えない（同じ章で自動に回り続けないように）。
    """
    progress = s.progress.progress()
    if not progress or (s.finish.completed() and not after_finish):
        return False
    pages = [
        ch
        for ch in progress.pages()
        if not (judged_by and ch.review_return.get("run") == judged_by)
    ]
    if any(held_by_ledger(s, ch, design) for ch in pages):
        return True
    # 読み込んだあとに道具のファイルが変わったプロセスは、どの道具で止めたかを正しく比べられない
    return any(held_by_tool(s, ch, design) for ch in pages) and TOOL == tool_digest()


def reopen(s: BookServices, ch: ChapterProgress, design: Data) -> bool:
    """止めた原因が章の外で直っていれば、検査し直す。"""
    by_ledger = held_by_ledger(s, ch, design)
    if not (by_ledger or held_by_tool(s, ch, design)):
        return False
    r = ch.review_return
    r["ledger_followed"] = by_ledger
    # この章の設計が変わっていれば、進み具合は作り直されて review_return がない
    ch.status = "todo"
    r["design"] = fingerprint(design)
    r["state"] = "approved"
    return True


def for_planner(ticket: Data) -> bool:
    return any(e["owner"] in ("detail", "outline") for e in ticket.get("issues", []))


def returnable(ticket: Data) -> bool:
    """計画に戻せるか。回数を使い切った章も、止めたあとに道具が変わっていれば 1 回だけ戻す。"""
    if ticket.get("state") == "pending":
        return allowed(ticket)
    return ticket.get("state") == "held" and ticket.get("tool") != TOOL and for_planner(ticket)


def pending(s: BookServices, design: Data, after_finish: bool = False) -> dict[str, Data]:
    """計画に戻す章。仕上げのあとは、止めた原因の道具が変わった章だけを、頼まれたときに戻す。"""
    if not design or design.get("unresolved"):
        return {}
    progress = s.progress.progress()
    if not progress or progress.design_version != f"v{design['version']:03d}":
        return {}
    return {
        ch.id: ch.review_return
        for ch in progress.chapters
        if ch.status == "needs_human"
        and (
            not s.finish.completed()
            or ch.review_return.get("revision")
            or (after_finish and ch.review_return.get("tool") != TOOL)
        )
        and returnable(ch.review_return)
        and unchanged(s, ch, design)
        and not held_by_ledger(s, ch, design)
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
        for ch in progress.pages()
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
        returned = False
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
            returned = True
        s.progress.save_progress(progress)
        # 1 つの章の項目は、章の再検査で一緒に確かめて閉じる（resolve_revision）
        if returned and len(ctx["pages"]) > 1:
            s.revisions.wait_for_chapters(ctx["revision_id"])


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


def returned_revisions(s: BookServices) -> set[str]:
    """計画に戻して直している章に結びついた項目。章が合格すれば resolve_revision が閉じる。"""
    progress = s.progress.progress()
    entries = [
        e
        for ch in (progress.chapters if progress else [])
        if ch.review_return.get("state") in ("pending", "approved")
        for e in ch.review_return.get("issues", [])
        if e.get("revision")
    ]
    if not entries:
        return set()
    return {item.id for item in s.revisions.items() if any(matches(e, item) for e in entries)}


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
