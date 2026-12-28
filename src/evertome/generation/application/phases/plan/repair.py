"""査読から戻った計画案は実行のチェックポイントにだけ保存し、承認後に版を作る。"""

import re
from typing import Any

from evertome.common.files import read_json, write_json_atomic
from evertome.generation.application import review_returns as returns
from evertome.generation.application.services import services_of
from evertome.generation.domain.design import Outline, PartDetail
from evertome.generation.domain.evidence import fingerprint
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


def split_errors(node: NodeContext, errors: list[Data]) -> tuple[list[Data], list[Data]]:
    """直せる指摘と、対象外の章だけへの指摘に分ける。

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
        (outside if others else ours).append(error)
    return ours, outside


def scope(node: NodeContext) -> str:
    if not node.context.get("candidate"):
        return ""
    return (
        "\n実行査読からの再計画。変更できるのは次の章だけ。部・章のID、順、表紙に載る題、他章を保つ。対象外の改変が必要なら未解決として報告する。"
        + "、".join(node.context["tickets"])
        + "。指摘と修正の対応を確認する。全章が対象で構成に戻ったとき、自動規約のうち"
        "表示に矛盾する行だけを除く。それ以外の規約・明示要件は変更しない。\n"
    )


def merge_outline(node: NodeContext, outline: Outline) -> Data:
    ctx = node.context
    old = Candidate(ctx["candidate"]).outline()
    if all(c.id in ctx["tickets"] for part in old.parts for c in part.chapters) and any(
        e["owner"] == "outline" for ticket in ctx["tickets"].values() for e in ticket["issues"]
    ):
        # 全章が対象でも、変更できる規約は既存の表示矛盾だけ。
        kept = [x for x in old.conventions if not display_conflict(x)]
        if kept != old.conventions and outline.conventions == kept:
            old.conventions = kept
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
