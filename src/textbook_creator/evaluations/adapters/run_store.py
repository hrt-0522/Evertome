"""採点の記録のファイル（#346）：books/.evaluations/<本の ID>.jsonl に 1 回 1 行で足していく。

books/ の下に置くのは、配布の記録（books/.publish/）と同じく今だけ。評価の基盤の置き場は、観測の
基盤の置き場ができたらそちらへ移す（docs/design/evaluation.md）。
"""

import json
from pathlib import Path

from textbook_creator.common.file_lock import FileStateLock
from textbook_creator.evaluations.domain.runs import EvaluationRun


class JsonlRunStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.lock = FileStateLock.for_path(root / ".records.lock")

    def path_for(self, book_id: str) -> Path:
        # 本の ID はフォルダ名なので、道の区切りと隠しファイルの頭だけを断る
        if not book_id or book_id.startswith(".") or any(mark in book_id for mark in "/\\\0"):
            raise ValueError(f"本の ID の書き方ではありません：{book_id[:80]}")
        return self.root / f"{book_id}.jsonl"

    def append(self, run: EvaluationRun) -> None:
        path = self.path_for(run.book_id)
        line = json.dumps(run.to_json(), ensure_ascii=False, separators=(",", ":"))
        with self.lock.hold():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")

    def runs(self, book_id: str) -> list[EvaluationRun]:
        path = self.path_for(book_id)
        if not path.is_file():
            return []
        with self.lock.hold():
            lines = path.read_text(encoding="utf-8").splitlines()
        return [EvaluationRun.from_json(json.loads(line)) for line in lines if line.strip()]
