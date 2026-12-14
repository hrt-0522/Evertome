"""観測が記録を読む口。"""

from typing import Any, Protocol


class UnknownRecordError(LookupError):
    """読もうとした実行・スパン・ログの記録がない（置き場の外を指したときも）。"""


class InvalidOffsetError(ValueError):
    """スパンを読む位置が、行の頭ではない（前に返した位置ではない）。"""


class SpanStore(Protocol):
    """実行ごとのスパンの記録。"""

    def finished_spans(self, run_id: str) -> list[dict[str, Any]]:
        """終わったスパン（記録した順）。"""
        ...

    def span_page(
        self, run_id: str, offset: int, limit: int | None
    ) -> tuple[list[dict[str, Any]], int, bool]:
        """offset から limit 個までの終わったスパン、次に読む位置、まだ残っているか。"""
        ...

    def open_spans(self, run_id: str) -> list[dict[str, Any]]:
        """今開いているスパン。"""
        ...

    def finished_size(self, run_id: str) -> int:
        """終わったスパンの記録の大きさ（伸びたかを見分ける）。"""
        ...

    def change_mark(self, run_id: str) -> tuple[tuple[int, int], ...]:
        """終わったスパンと開いているスパンの記録が変わったかを見分ける印。"""
        ...

    def session_log(self, run_id: str, log_name: str, tail: int) -> list[Any]:
        """エージェントのセッションの生ログの終わりから tail 行。"""
        ...
