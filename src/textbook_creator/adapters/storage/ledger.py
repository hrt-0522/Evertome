"""決めごと台帳の読み書き（write/ledger.json と、矛盾を残す write/conflicts.md）。

台帳の項目の形と、承認・却下・矛盾の見分け方などの規則は domain/ledger.py。
規則と読み書きをつなぐのは application/ledger.py の Ledger。
"""

from textbook_creator.common.files import now_iso, read_json, write_json_atomic
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.ledger import Conflict, LedgerEntry


class LedgerFile:
    """domain/ports.py の LedgerRepository の実装。"""

    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths

    def load(self) -> list[LedgerEntry]:
        """決定・候補・却下のすべて。"""
        data = read_json(self.paths.ledger_path) or {}
        return [LedgerEntry.model_validate(entry) for entry in data.get("entries", [])]

    def save(self, entries: list[LedgerEntry]) -> None:
        write_json_atomic(
            self.paths.ledger_path,
            {"updated_at": now_iso(), "entries": [entry.model_dump() for entry in entries]},
        )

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
