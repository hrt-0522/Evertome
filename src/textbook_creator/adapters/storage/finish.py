"""仕上げの人の確認の状態（finish/state.json）と報告（finish/report.json）の読み書き。

状態の移り方は application/records.py の Finishing、章を実行に戻す規則は domain/book.py。
"""

from typing import Any

from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.domain.layout import BookPaths


class FinishFile:
    """domain/ports.py の FinishRepository の実装。"""

    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths

    def state(self) -> dict[str, Any]:
        return read_json(self.paths.finish_state_path) or {}

    def save_state(self, state: dict[str, Any]) -> None:
        write_json_atomic(self.paths.finish_state_path, state)

    def clear_state(self) -> None:
        self.paths.finish_state_path.unlink(missing_ok=True)

    def report(self) -> dict[str, Any] | None:
        return read_json(self.paths.finish_report_path)
