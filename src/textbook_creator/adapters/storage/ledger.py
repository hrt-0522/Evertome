"""決めごと台帳の読み書き（write/ledger.json と、矛盾を残す write/conflicts.md）。

台帳の項目の形と、矛盾・重なりの見分け方は domain/ledger.py。
"""

from textbook_creator.common.files import now_iso, read_json, write_json_atomic
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.ledger import (
    Conflict,
    LedgerCandidate,
    LedgerEntry,
    LedgerError,
    LedgerStatus,
    all_conflicts,
    find_conflict,
    is_duplicate,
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
