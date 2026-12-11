"""本の設定のファイル（<本>/book.json）の読み書き（ports の BookMetaRepository。#306）。"""

from pathlib import Path
from typing import Any

from textbook_creator.adapters.storage.lock import FileStateLock
from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.domain.book import BookMeta
from textbook_creator.domain.layout import BookPaths


class BookMetaFile:
    def __init__(self, path: Path, lock: FileStateLock | None = None) -> None:
        self.path = path
        # 本のロック。渡さなければ、book.json と同じフォルダの .state.lock を使う
        self.lock = lock or FileStateLock.for_path(BookPaths(path.parent).state_lock_path)

    def read(self) -> BookMeta | None:
        data = read_json(self.path)
        if not data:
            return None
        return BookMeta.model_validate(data)

    def update(self, **changes: Any) -> BookMeta:
        with self.lock.hold():
            current = self.read() or BookMeta()
            updated = current.model_copy(update=changes)
            write_json_atomic(self.path, updated.to_file())
        return updated

    def create(self, meta: BookMeta) -> None:
        """新しい本の book.json を書く（渡した項目だけ）。"""
        write_json_atomic(self.path, meta.to_file())
