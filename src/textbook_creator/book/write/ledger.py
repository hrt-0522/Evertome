"""決めごと台帳：ぶれてはいけないことだけを小さく持ち、執筆に必ず見せる（design.md 5 節）。

- 最初の形は設計書の用語集と本全体の決まりから作る
- 章が合格したときだけ、その章の最後の周の候補を入れる。入れる前に既にある項目と照らし、
  矛盾したら入れずに conflicts.md に残す（食い違いを、生まれたその場で見つける）
- 「使ってはいけない言い方」は、機械の検査が本文と図から文字列で探す
- 台帳は全フェーズで 1 つ。項目には状態がある。決定（decided）だけを機械の検査と役が守る。
  仕上げと修正から来たものは候補（candidate）として入れ、人が承認したら決定にする。
  却下したもの（rejected）も残し、同じ候補をまた足さない
"""

from dataclasses import dataclass
from typing import Any

from textbook_creator.book.workspace import BookPaths
from textbook_creator.book.write.schemas import LedgerCandidate, LedgerEntry, LedgerStatus
from textbook_creator.common.files import now_iso, read_json, write_json_atomic

PLAN_DECIDED = "計画"


class LedgerError(ValueError):
    """人の操作（承認・却下・書き換え）が今の台帳では行えない。"""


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


def all_conflicts(candidate: LedgerCandidate, entries: list[LedgerEntry]) -> list[Conflict]:
    """候補と矛盾する決定をすべて返す。

    find_conflict の 3 つに加えて、決定の正しい値の中に、候補が使ってはいけないとする言い方が
    入っているもの（「資格情報（書き込みの資格情報…）」と、資格情報を禁じる候補など）も矛盾とする。
    """
    found = []
    for entry in entries:
        conflict = find_conflict(candidate, [entry])
        if conflict is None and any(phrase and phrase in entry.value for phrase in candidate.avoid):
            conflict = Conflict(
                candidate, entry, "台帳の正しい値に、この候補が使ってはいけない言い方が入っている"
            )
        if conflict is not None:
            found.append(conflict)
    return found


# 決定を置き換えてよい出どころ（計画と実行の章で決めたことは、人が置き換えるときだけ変える）
REPLACEABLE_ORIGINS = ("仕上げ", "修正")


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

    def all_entries(self) -> list[LedgerEntry]:
        """決定・候補・却下のすべて。"""
        data = read_json(self.paths.ledger_path) or {}
        return [LedgerEntry.model_validate(entry) for entry in data.get("entries", [])]

    def entries(self) -> list[LedgerEntry]:
        """決定した項目だけ（機械の検査と役が守るもの）。"""
        return [entry for entry in self.all_entries() if entry.status == "decided"]

    def candidates(self) -> list[LedgerEntry]:
        return [entry for entry in self.all_entries() if entry.status == "candidate"]

    def save(self, entries: list[LedgerEntry]) -> None:
        numbers = [int(entry.id[1:]) for entry in entries if entry.id[1:].isdigit()]
        next_number = max(numbers, default=0) + 1
        for entry in entries:
            if not entry.id:
                entry.id = f"L{next_number:03d}"
                next_number += 1
        write_json_atomic(
            self.paths.ledger_path,
            {"updated_at": now_iso(), "entries": [entry.model_dump() for entry in entries]},
        )

    def merge(
        self,
        decided_in: str,
        candidates: list[LedgerCandidate],
        status: LedgerStatus = "decided",
    ) -> tuple[list[LedgerEntry], list[Conflict]]:
        """候補を入れる。決定した項目と矛盾したものは返し、conflicts.md に残す。

        status が decided なら決定として（実行で章が合格したとき）入れ、矛盾したものは入れない。
        candidate なら候補として（仕上げ・修正。振り分けか人が承認するまで使わない）入れ、
        矛盾したものも候補に入れて理由をメモする（決定のほうが原稿の多数派に合わないこともあるので、
        振り分けで決める。design.md 5 節）。決定・候補・却下のどれかと同じものは足さない。
        """
        entries = self.all_entries()
        decided = [entry for entry in entries if entry.status == "decided"]
        added: list[LedgerEntry] = []
        conflicts: list[Conflict] = []
        for candidate in candidates:
            if is_duplicate(candidate, entries):
                continue
            conflict = find_conflict(candidate, decided)
            note = ""
            if conflict is not None:
                conflicts.append(conflict)
                if status == "decided":
                    continue
                existing = conflict.existing
                note = f"{existing.id}（{existing.value}）と矛盾する。{conflict.reason}"
            entry = LedgerEntry(
                **candidate.model_dump(), decided_in=decided_in, status=status, note=note
            )
            entries.append(entry)
            added.append(entry)
            if status == "decided":
                decided.append(entry)
        self.save(entries)
        if conflicts:
            self.record_conflicts(decided_in, conflicts)
        return added, conflicts

    def find(self, entry_id: str) -> tuple[list[LedgerEntry], LedgerEntry]:
        entries = self.all_entries()
        for entry in entries:
            if entry.id == entry_id:
                return entries, entry
        raise KeyError(entry_id)

    def conflicts(self, entry_id: str) -> list[Conflict]:
        """候補と矛盾する決定。"""
        entries, entry = self.find(entry_id)
        return all_conflicts(entry, [other for other in entries if other.status == "decided"])

    def approve(self, entry_id: str, replace: bool = False) -> LedgerEntry:
        """候補を決定にする。

        決定した項目と矛盾していれば、replace でなければ承認しない（先に書き換えるか却下する）。
        replace なら、矛盾する決定を却下にして（この候補に置き換えたとメモする）承認する。
        """
        entries, entry = self.find(entry_id)
        if entry.status != "candidate":
            raise LedgerError(f"{entry_id} は候補ではない")
        decided = [other for other in entries if other.status == "decided"]
        conflicts = all_conflicts(entry, decided)
        if conflicts and not replace:
            conflict = conflicts[0]
            raise LedgerError(
                f"{entry_id} は {conflict.existing.id}（{conflict.existing.subject}：「"
                f"{conflict.existing.value}」）と矛盾する。{conflict.reason}"
            )
        for conflict in conflicts:
            conflict.existing.status = "rejected"
            conflict.existing.note = f"{entry_id}（「{entry.value}」）に置き換えた"
        entry.status = "decided"
        entry.note = ""
        self.save(entries)
        return entry

    def reject(self, entry_id: str, note: str = "") -> LedgerEntry:
        entries, entry = self.find(entry_id)
        if entry.status != "candidate":
            raise LedgerError(f"{entry_id} は候補ではない")
        entry.status = "rejected"
        if note:
            entry.note = note
        self.save(entries)
        return entry

    def update(self, changed: list[LedgerEntry]) -> None:
        """自動の振り分けが変えた項目（状態とメモ）を書き戻す。"""
        by_id = {entry.id: entry for entry in changed}
        entries = [by_id.get(entry.id, entry) for entry in self.all_entries()]
        self.save(entries)

    def edit(
        self,
        entry_id: str,
        subject: str | None = None,
        value: str | None = None,
        avoid: list[str] | None = None,
    ) -> LedgerEntry:
        """候補を承認する前に直す（広すぎる「使ってはいけない言い方」を削るなど）。"""
        entries, entry = self.find(entry_id)
        if entry.status != "candidate":
            raise LedgerError(f"{entry_id} は候補ではない（決定した項目は画面からは変えない）")
        if subject is not None:
            entry.subject = subject.strip() or entry.subject
        if value is not None:
            if not value.strip():
                raise LedgerError("正しい値が空")
            entry.value = value.strip()
        if avoid is not None:
            entry.avoid = [phrase.strip() for phrase in avoid if phrase.strip()]
        self.save(entries)
        return entry

    def counts(self) -> dict[str, int]:
        counts = {"decided": 0, "candidate": 0, "rejected": 0}
        for entry in self.all_entries():
            counts[entry.status] += 1
        return counts

    def record_conflicts(self, decided_in: str, conflicts: list[Conflict]) -> None:
        path = self.paths.conflicts_path
        lines = [] if path.exists() else ["# 台帳と矛盾したので入れなかった候補", ""]
        lines.append(f"## {decided_in}（{now_iso()[:10]}）")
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
