"""査読から戻った計画案は実行のチェックポイントにだけ保存し、承認後に版を作る。"""

import re
from typing import Any

from evertome.common.files import read_json, write_json_atomic
from evertome.generation.application import review_returns as returns
from evertome.generation.application.prompts import json_block
from evertome.generation.application.services import services_of
from evertome.generation.domain.design import Outline, PartDetail
from evertome.generation.domain.evidence import fingerprint
from evertome.generation.domain.ledger import PLAN_DECIDED, avoid_hits, render_ledger
from evertome.generation.domain.line_contract import display_conflict
from evertome.generation.domain.node_notes import note, put_note
from evertome.generation.domain.ports import PlanRepository
from evertome.workflow import NodeContext

Data = dict[str, Any]


class Candidate:
    def __init__(self, data: Data):
        self.data = data

    def outline(self) -> Outline:
        return Outline.model_validate(self.data["outline"])

    def details(self) -> list[PartDetail]:
        return [PartDetail.model_validate(p) for p in self.data["parts"]]

    def part(self, part_id: str) -> PartDetail | None:
        return next((p for p in self.details() if p.part_id == part_id), None)


def view(node: NodeContext) -> Candidate | PlanRepository:
    data = node.context.get("candidate")
    return Candidate(data) if data else services_of(node).plan


def about_conventions(error: Data) -> bool:
    """本全体の決まりへの指摘か。"""
    text = f"{error.get('location', '')} {error.get('problem', '')}"
    return bool(re.search(r"conventions|全体規約|(?:本全体|全体)の決まり", text))


def named_conventions(node: NodeContext, errors: list[Data]) -> set[int]:
    """指摘が名指しした決まりの行。番号か、引いた言葉で探す。再計画で直せるのはここだけ。"""
    texts = [
        " ".join(str(e.get(key, "")) for key in ("location", "problem", "reason", "fix"))
        for e in errors
        if about_conventions(e)
    ]
    rules = Candidate(node.context["candidate"]).outline().conventions
    found = {int(n) for text in texts for n in re.findall(r"conventions\[([0-9]+)\]", text)}
    quotes = [
        q for text in texts for q in re.findall(r"[「『`“\"]([^「」『』`“”\"]{3,})[」』`”\"]", text)
    ]
    found |= {i for i, rule in enumerate(rules) if any(quote in rule for quote in quotes)}
    return {i for i in found if i < len(rules)}


def asked_errors(node: NodeContext) -> list[Data]:
    """この再計画が受けた指摘。章の査読から戻ったものと、いまの周のもの。"""
    returned = [e for ticket in node.context["tickets"].values() for e in ticket["issues"]]
    return returned + list(node.context.get("errors", []))


def split_errors(node: NodeContext, errors: list[Data]) -> tuple[list[Data], list[Data]]:
    """直せる指摘と、再計画では直せない指摘に分ける。

    再計画では対象外の章を書き換えられない。道具の検査が増えると、前に確定した章にも指摘が付くので、
    それで対象の章の直しまで捨てない。
    """
    if not node.context.get("candidate"):
        return errors, []
    ours: list[Data] = []
    outside: list[Data] = []
    for error in errors:
        chapters = set(re.findall(r"ch[0-9]{2}", error["location"]))
        others = chapters and not chapters & set(node.context["tickets"])
        # どの行か分からない決まりへの指摘は、再計画では直しようがない
        fixed = about_conventions(error) and not named_conventions(node, [error])
        (outside if others or fixed else ours).append(error)
    return ours, outside


def scope(node: NodeContext) -> str:
    if not node.context.get("candidate"):
        return ""
    rules = Candidate(node.context["candidate"]).outline().conventions
    named = [rules[i] for i in sorted(named_conventions(node, asked_errors(node)))]
    return (
        "\n実行査読からの再計画。変更できるのは次の章だけ。部・章のID、順、表紙に載る題、他章を保つ。"
        + "、".join(node.context["tickets"])
        + "。unmet は、要件の約束をいまの部品で果たせないときだけに使う。"
        "対象外を変えられないことは unmet に書かない。"
        "指摘と修正の対応を確認する。全章が対象で構成に戻ったとき、自動規約のうち"
        "表示に矛盾する行だけを除く。"
        + (
            "本全体の決まり（conventions）のうち、指摘が名指しした次の行は構成で直す。"
            "行の数と順は保つ：" + "／".join(named) + "。"
            if named
            else ""
        )
        + "それ以外の規約・明示要件は変更しない。\n"
        + decided_later(node)
    )


def decided_later(node: NodeContext) -> str:
    """計画のあとに、章・仕上げ・修正で決めたこと。計画で決めたことは、構成に書いてある。"""
    entries = [e for e in services_of(node).ledger.entries() if e.decided_in != PLAN_DECIDED]
    if not entries:
        return ""
    return (
        "\n## 書き進めて決めたこと（決めごと台帳）\n\n"
        "変更する章では、合格の条件・問い・解答・補足・図の文も、この決まりに合わせる。"
        "指摘された所のほかに食い違う文があれば、一緒に直す。\n\n" + render_ledger(entries) + "\n\n"
    )


def avoided_wording(node: NodeContext) -> list[Data]:
    """直す章の説明・問い・図に残った、台帳で使わない言い方。

    組み立てるときに設計から差し込まれるので、執筆役には直せない。合格の条件は、
    「〜とは書かない」と引くことがあるので見ない。
    """
    if not node.context.get("candidate"):
        return []
    entries = services_of(node).ledger.entries()
    fixable = {
        chapter_id
        for chapter_id, ticket in node.context["tickets"].items()
        if any(issue["owner"] == "detail" for issue in ticket["issues"])
    }
    return [
        dict(
            target=part.part_id,
            location=f"{chapter.chapter_id} {section.id} #{number}",
            problem=f"台帳で使わない言い方「{phrase}」がある",
            fix=f"{entry.subject}は「{entry.value}」と書く（決めごと台帳 {entry.id}）",
        )
        for part in Candidate(node.context["candidate"]).details()
        for chapter in part.chapters
        if chapter.chapter_id in fixable
        for section in chapter.sections
        for number, point in enumerate(section.points, 1)
        for phrase, entry in avoid_hits(point_text(point), entries)
    ]


def point_text(point: Any) -> str:
    return point if isinstance(point, str) else json_block(point.model_dump(mode="json"))


def merge_outline(node: NodeContext, outline: Outline) -> Data:
    ctx = node.context
    old = Candidate(ctx["candidate"]).outline()
    whole = all(c.id in ctx["tickets"] for part in old.parts for c in part.chapters) and any(
        e["owner"] == "outline" for ticket in ctx["tickets"].values() for e in ticket["issues"]
    )
    kept = [x for x in old.conventions if not display_conflict(x)]
    if whole and kept != old.conventions and outline.conventions == kept:
        old.conventions = kept  # 行を除けるのは、数直線の表示と矛盾するときだけ
    elif len(outline.conventions) == len(old.conventions):
        for i in named_conventions(node, asked_errors(node)):
            old.conventions[i] = outline.conventions[i]
    for part in old.parts:
        incoming = next((p for p in outline.parts if p.id == part.id), None)
        if incoming:
            chapters = {c.id: c for c in incoming.chapters}
            part.chapters = [
                chapters[c.id].model_copy(update={"title": c.title})
                if c.id in chapters
                and any(
                    e["owner"] == "outline" for e in ctx["tickets"].get(c.id, {}).get("issues", [])
                )
                else c
                for c in part.chapters
            ]
    return dict(ctx["candidate"], outline=old.model_dump())


def merge_detail(node: NodeContext, detail: PartDetail) -> Data:
    ctx = node.context
    parts = Candidate(ctx["candidate"]).details()
    chapters = {c.chapter_id: c for c in detail.chapters}
    for part in parts:
        if part.part_id == detail.part_id:
            part.chapters = [
                chapters.get(c.chapter_id, c)
                if any(
                    e["owner"] == "detail"
                    for e in ctx["tickets"].get(c.chapter_id, {}).get("issues", [])
                )
                else c
                for c in part.chapters
            ]
    return dict(ctx["candidate"], parts=[p.model_dump() for p in parts])


def sections(data: Data) -> dict[str, Any]:
    details = {c["chapter_id"]: c for part in data["parts"] for c in part["chapters"]}
    return {
        c["id"]: (c, details.get(c["id"])) for p in data["outline"]["parts"] for c in p["chapters"]
    }


def commit(node: NodeContext, *, rejected: bool = False) -> Data | None:
    s = services_of(node)
    ctx = node.context
    candidate = ctx["candidate"]
    with s.lock.hold():
        previous = s.plan.latest_design() or {}
        progress = s.progress.progress()
        # 途中で道具が変わると、戻せる章が増えることがある。受け持った章だけを照らす
        waiting = returns.pending(s, previous)
        if (
            not progress
            or returns.stopped(s)
            or fingerprint(previous) != ctx["parent"]
            or any(waiting.get(key) != ticket for key, ticket in ctx["tickets"].items())
        ):
            return None
        approved = None
        before, after = sections(previous), sections(candidate)
        failures = list(ctx.get("errors", []))
        if rejected or not ctx.get("review_attempts") or ctx.get("last_check") != "review":
            failures.append(dict(problem="再計画が未承認"))
        for chapter_id, ticket in ctx["tickets"].items():
            for i, owner in enumerate(("outline", "detail")):
                if (
                    any(e["owner"] == owner for e in ticket["issues"])
                    and before[chapter_id][i] == after[chapter_id][i]
                    and (
                        owner != "outline"
                        or previous["outline"].get("conventions")
                        == candidate["outline"].get("conventions")
                    )
                ):
                    failures.append(dict(problem=f"{chapter_id} の {owner} が未変更"))
        if any(before[c] != after.get(c) for c in before if c not in ctx["tickets"]):
            failures.append(dict(problem="対象外の変更"))
        outline = s.plan.outline()
        if (
            not outline
            or outline.model_dump() != previous["outline"]
            or [p.model_dump() for p in s.plan.details()] != previous["parts"]
        ):
            failures.append(dict(problem="計画の作業場に変更があるため保留"))
        if not failures:
            approved = s.plan.save_design(
                ctx["requirements_version"], candidate["outline"], candidate["parts"]
            )
        if approved:
            s.finish.require_recheck()
            for other in progress.chapters:
                if other.id not in ctx["tickets"] and returns.unchanged(s, other, previous):
                    other.review_return["design"] = fingerprint(approved)
        for key in ctx["tickets"]:
            chapter = progress.find(key)
            ticket = chapter.review_return
            ticket["history"].append(
                dict(
                    run=node.run_id, issues=ticket["issues"], errors=failures, design=ctx["parent"]
                )
            )
            if approved:
                ticket.update(state="approved", design=fingerprint(approved))
            else:
                ticket.update(state="held", tool=returns.TOOL)
                put_note(
                    chapter,
                    note(
                        "plan_rejected",
                        reason=chapter.note,
                        errors=[e["problem"] for e in failures],
                    ),
                )
        s.progress.save_progress(progress)
        return approved


def receipt(node: NodeContext, design: Data) -> None:
    ctx = node.context
    path = node.run_dir / f"quality-plan-{ctx['round']}.json"
    data = read_json(path, {})
    if not data or data.get("errors") or ctx.get("errors") or ctx.get("last_check") != "review":
        return
    data.update(
        design=fingerprint(design),
        version=design["version"],
        outline=fingerprint(design["outline"]),
        parent=ctx.get("parent"),
        detail_runs=ctx.get("detail_runs", {}),
        outline_round=ctx.get("outline_round"),
    )
    write_json_atomic(path, data)
