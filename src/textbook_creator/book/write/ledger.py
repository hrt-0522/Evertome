"""決めごと台帳：ぶれてはいけないことだけを小さく持ち、執筆に必ず見せる（設計.md 5 節）。

- 最初の形は設計書の用語集と本全体の決まりから作る
- 章が合格したときだけ、その章の最後の周の候補を入れる。入れる前に既にある項目と照らし、
  矛盾したら入れずに conflicts.md に残す（食い違いを、生まれたその場で見つける）
- 「使ってはいけない言い方」は、機械の検査が本文と図から文字列で探す
"""

from dataclasses import dataclass
from typing import Any

from textbook_creator.book.workspace import BookPaths
from textbook_creator.book.write.schemas import LedgerCandidate, LedgerEntry
from textbook_creator.engine.io import now_iso, read_json, write_json_atomic

PLAN_DECIDED = "計画"


def initial_entries(outline: dict[str, Any]) -> list[LedgerEntry]:
    entries = [
        LedgerEntry(
            kind="用語",
            subject=term["term"],
            value=term["term"],
            basis=f"設計書の用語集：{term['definition']}（初出 {term['first_chapter']}）",
            decided_in=PLAN_DECIDED,
        )
        for term in outline.get("glossary", [])
    ]
    entries += [
        LedgerEntry(
            kind="表記",
            subject=f"本全体の決まり {number}",
            value=convention,
            basis="設計書の本全体の決まり",
            decided_in=PLAN_DECIDED,
        )
        for number, convention in enumerate(outline.get("conventions", []), start=1)
    ]
    return entries


def normalized(text: str) -> str:
    return "".join(text.split()).casefold()


@dataclass(frozen=True)
class Conflict:
    candidate: LedgerCandidate
    existing: LedgerEntry
    reason: str


def find_conflict(candidate: LedgerCandidate, entries: list[LedgerEntry]) -> Conflict | None:
    for entry in entries:
        same_subject = entry.kind == candidate.kind and normalized(entry.subject) == normalized(
            candidate.subject
        )
        if same_subject and normalized(entry.value) != normalized(candidate.value):
            return Conflict(candidate, entry, "同じ決めごとに、違う値が決まっている")
        if candidate.value in entry.avoid:
            return Conflict(candidate, entry, "この値は、台帳で使ってはいけない言い方になっている")
        if entry.value in candidate.avoid:
            return Conflict(candidate, entry, "台帳の正しい値を、使ってはいけない言い方にしている")
    return None


def is_duplicate(candidate: LedgerCandidate, entries: list[LedgerEntry]) -> bool:
    return any(
        entry.kind == candidate.kind
        and normalized(entry.subject) == normalized(candidate.subject)
        and normalized(entry.value) == normalized(candidate.value)
        for entry in entries
    )


class Ledger:
    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths

    def entries(self) -> list[LedgerEntry]:
        data = read_json(self.paths.ledger_path) or {}
        return [LedgerEntry.model_validate(entry) for entry in data.get("entries", [])]

    def save(self, entries: list[LedgerEntry]) -> None:
        write_json_atomic(
            self.paths.ledger_path,
            {"updated_at": now_iso(), "entries": [entry.model_dump() for entry in entries]},
        )

    def merge(
        self, chapter_id: str, candidates: list[LedgerCandidate]
    ) -> tuple[list[LedgerEntry], list[Conflict]]:
        """合格した章の候補を入れる。矛盾したものは入れずに返し、conflicts.md に残す。"""
        entries = self.entries()
        added: list[LedgerEntry] = []
        conflicts: list[Conflict] = []
        for candidate in candidates:
            if is_duplicate(candidate, entries):
                continue
            conflict = find_conflict(candidate, entries)
            if conflict is not None:
                conflicts.append(conflict)
                continue
            entry = LedgerEntry(**candidate.model_dump(), decided_in=chapter_id)
            entries.append(entry)
            added.append(entry)
        self.save(entries)
        if conflicts:
            self.record_conflicts(chapter_id, conflicts)
        return added, conflicts

    def record_conflicts(self, chapter_id: str, conflicts: list[Conflict]) -> None:
        path = self.paths.conflicts_path
        lines = [] if path.exists() else ["# 台帳と矛盾したので入れなかった候補", ""]
        lines.append(f"## {chapter_id}（{now_iso()[:10]}）")
        lines.append("")
        for conflict in conflicts:
            candidate, existing = conflict.candidate, conflict.existing
            lines.append(
                f"- 〔{candidate.kind}〕{candidate.subject}：「{candidate.value}」"
                f" ← 台帳の「{existing.value}」（{existing.decided_in} で決めた）。"
                f"{conflict.reason}"
            )
        lines.append("")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            file.write("\n".join(lines) + "\n")


def avoid_hits(text: str, entries: list[LedgerEntry]) -> list[tuple[str, LedgerEntry]]:
    return [
        (phrase, entry)
        for entry in entries
        for phrase in entry.avoid
        if phrase.strip() and phrase in text
    ]


def render_ledger(entries: list[LedgerEntry]) -> str:
    """執筆と内容精査のプロンプトに入れる形。"""
    if not entries:
        return "（まだ項目はありません）"
    lines = [
        "| 種類 | 何について | 正しい値 | 使ってはいけない言い方 | 決めた章 |",
        "|---|---|---|---|---|",
    ]
    for entry in entries:
        avoid = "、".join(entry.avoid) or "—"
        lines.append(
            f"| {entry.kind} | {entry.subject} | {entry.value} | {avoid} | {entry.decided_in} |"
        )
    return "\n".join(lines)
