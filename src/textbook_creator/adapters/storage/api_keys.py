"""入口の鍵と監査の記録の置き場（books/.server/。#151）。

- api-keys.json：鍵の記録（値は持たず、秘密のハッシュだけ）。持ち主だけが読める（0600）
- audit.jsonl：書き換える操作の記録（1 行 1 件の追記）
"""

import os
from pathlib import Path
from typing import Any

from textbook_creator.common.files import append_json_line, read_json, write_json_atomic
from textbook_creator.domain.api_keys import ApiKey

SERVER_DIR_NAME = ".server"


def server_dir(books_dir: Path) -> Path:
    return books_dir / SERVER_DIR_NAME


class ApiKeyFile:
    def __init__(self, books_dir: Path) -> None:
        self.dir = server_dir(books_dir)
        self.path = self.dir / "api-keys.json"

    def keys(self) -> list[ApiKey]:
        data = read_json(self.path) or {}
        return [ApiKey.from_json(item) for item in data.get("keys", [])]

    def save(self, keys: list[ApiKey]) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.dir, 0o700)
        write_json_atomic(self.path, {"keys": [key.to_json() for key in keys]})
        os.chmod(self.path, 0o600)


class AuditFile:
    def __init__(self, books_dir: Path) -> None:
        self.path = server_dir(books_dir) / "audit.jsonl"

    def append(self, record: dict[str, Any]) -> None:
        append_json_line(self.path, record)
