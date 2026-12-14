"""観測が記録を読む口。"""

from typing import Any, Protocol

from evertome.observability.domain.usage import DailyUsage, UsageWindow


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

    def finished_sizes(self) -> dict[str, int]:
        """実行ごとの終わったスパンの記録の大きさ（全部の実行が変わったかを見分ける）。"""
        ...

    def session_log(self, run_id: str, log_name: str, tail: int) -> list[Any]:
        """エージェントのセッションの生ログの終わりから tail 行。"""
        ...


class RunTotalsQuery(Protocol):
    """全部の実行の合計を 1 度に数える問い合わせ（DuckDB。ADR 0092）。"""

    def run_totals(self) -> dict[str, dict[str, Any]]:
        """実行ごとの合計（記録のない実行は入らない）。"""
        ...


class DailyUsageQuery(Protocol):
    """本をまたいで、日ごと・本ごとの費用を数える問い合わせ（#534）。"""

    def daily(self, window: UsageWindow) -> list[DailyUsage]:
        """日・本の順に並べる。記録のない日と本は入らない。"""
        ...
