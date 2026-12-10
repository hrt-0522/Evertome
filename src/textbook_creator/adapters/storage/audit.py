"""書き換える操作の記録の置き場（books/.server/audit.jsonl。#151）。1 行 1 件の追記。"""

from pathlib import Path
from typing import Any

from textbook_creator.common.files import append_json_line

SERVER_DIR_NAME = ".server"


class AuditFile:
    def __init__(self, books_dir: Path) -> None:
        self.path = books_dir / SERVER_DIR_NAME / "audit.jsonl"

    def append(self, record: dict[str, Any]) -> None:
        append_json_line(self.path, record)
