"""記録のファイルを DuckDB でその場で読む（#505。ADR 0092）。

取り込まない・置き場にしない（その都度メモリの中で開く）。SQL は問いごとにここに決めて書き、
外から受け取らない。開くときに記録の置き場だけを許してから、外を読めなくする（この順でないと
設定できない）。列の形は約束 2（contracts/telemetry.py の SpanRecord）に合わせて渡し、推測させない。
"""

from pathlib import Path
from typing import Any

import duckdb

from evertome.contracts import telemetry as semconv
from evertome.observability.domain.usage import DailyUsage, UsageWindow

# spans.jsonl の 1 行の枠（約束 2）。属性は名前に点が入るので JSON のまま読む
SPAN_COLUMNS = (
    "{trace_id: 'VARCHAR', span_id: 'VARCHAR', parent_span_id: 'VARCHAR', name: 'VARCHAR',"
    " start_time: 'TIMESTAMPTZ', end_time: 'TIMESTAMPTZ', status: 'VARCHAR',"
    " attributes: 'JSON', events: 'JSON', links: 'JSON'}"
)
TOKEN_KEYS = (
    semconv.INPUT_TOKENS,
    semconv.OUTPUT_TOKENS,
    semconv.CACHE_READ_TOKENS,
    semconv.CACHE_CREATION_TOKENS,
)


def open_reader(records_dir: Path) -> duckdb.DuckDBPyConnection:
    """記録の置き場だけを読める DuckDB（メモリの中）。"""
    connection = duckdb.connect(":memory:")
    connection.execute("SET allowed_directories = [?]", [str(records_dir.resolve())])
    connection.execute("SET enable_external_access = false")
    connection.execute("SET lock_configuration = true")
    return connection


def attribute(name: str, sql_type: str) -> str:
    """属性 1 つを取り出す式（名前は名前の一覧の定数だけ。外からの文字は入れない）。"""
    return f"""try_cast(attributes ->> '$."{name}"' as {sql_type})"""


def run_totals_sql(spans_glob: str) -> str:
    agent = f"{attribute(semconv.KIND, 'VARCHAR')} = '{semconv.KIND_AGENT}'"
    wait = f"{attribute(semconv.KIND, 'VARCHAR')} = '{semconv.KIND_WAIT}'"
    seconds = "coalesce(epoch(end_time) - epoch(start_time), 0)"
    tokens = ",\n".join(
        f'sum({attribute(key, "BIGINT")}) filter (where {agent}) as "{key}"' for key in TOKEN_KEYS
    )
    return f"""
        select
            regexp_extract(filename, '([^/\\\\]+)[/\\\\]spans\\.jsonl$', 1) as run_id,
            count(*) filter (where {agent}) as count,
            coalesce(sum({seconds}) filter (where {agent}), 0) as seconds,
            coalesce(
                sum(coalesce({attribute(semconv.COST_USD, "DOUBLE")}, 0)) filter (where {agent}), 0
            ) as cost_usd,
            count(*) filter (where {agent} and status in ('error', 'denied')) as errors,
            {tokens},
            coalesce(sum({seconds}) filter (where {wait}), 0) as wait_seconds
        from read_json(
            '{spans_glob}',
            format = 'newline_delimited',
            columns = {SPAN_COLUMNS},
            ignore_errors = true,
            filename = true
        )
        -- 書きかけの最後の行は、ignore_errors でも空の行として残る
        where span_id is not null
        group by all
    """


class SpanQueries:
    """runs/ の下の全部の実行の spans.jsonl を、1 つの問い合わせで読む。"""

    def __init__(self, runs_dir: Path) -> None:
        self.runs_dir = runs_dir.resolve()

    def run_totals(self, *, preserve_missing: bool = False) -> dict[str, dict[str, Any]]:
        """実行ごとの合計（summarize_run_totals と同じ形と答え）。記録のない実行は入らない。"""
        if not any(self.runs_dir.glob("*/spans.jsonl")):
            return {}
        connection = open_reader(self.runs_dir)
        try:
            # glob は置き場の下の決まった形だけ（引数にできないので、文字はここで作る）
            spans_glob = (self.runs_dir / "*" / "spans.jsonl").as_posix().replace("'", "''")
            cursor = connection.execute(run_totals_sql(spans_glob))
            names = [column[0] for column in cursor.description]
            rows = cursor.fetchall()
        finally:
            connection.close()
        totals = {}
        for row in rows:
            values = dict(zip(names, row, strict=True))
            run_id = values.pop("run_id")
            totals[run_id] = {
                "count": int(values["count"]),
                "seconds": float(values["seconds"]),
                "cost_usd": float(values["cost_usd"]),
                "errors": int(values["errors"]),
                **{
                    key: (
                        None if preserve_missing and values[key] is None else int(values[key] or 0)
                    )
                    for key in TOKEN_KEYS
                },
                "wait_seconds": float(values["wait_seconds"]),
            }
        return totals


# 本のフォルダの下の、実行と仕事の記録（books/<本>/runs/<実行>/、books/<本>/jobs/<仕事>/）
SEPARATOR = "[/\\\\]"
BOOK_OF_RECORD = (
    f"regexp_extract(filename, '([^/\\\\]+){SEPARATOR}(?:runs|jobs){SEPARATOR}[^/\\\\]+"
    f"{SEPARATOR}spans\\.jsonl$', 1)"
)


def daily_usage_sql(globs: list[str]) -> str:
    agent = f"{attribute(semconv.KIND, 'VARCHAR')} = '{semconv.KIND_AGENT}'"
    # 時差を足してから日にする（TIMESTAMP にして、セッションの時間帯に左右されないように）
    local_day = "cast(make_timestamp(cast((epoch(start_time) + ?) * 1000000 as BIGINT)) as DATE)"
    tokens = ",\n".join(
        f'coalesce(sum(coalesce({attribute(key, "BIGINT")}, 0)), 0) as "{key}"'
        for key in TOKEN_KEYS
    )
    sources = ", ".join(f"'{glob}'" for glob in globs)
    return f"""
        select
            cast({local_day} as VARCHAR) as day,
            {BOOK_OF_RECORD} as book_id,
            count(*) as agent_calls,
            coalesce(sum(coalesce({attribute(semconv.COST_USD, "DOUBLE")}, 0)), 0) as cost_usd,
            {tokens}
        from read_json(
            [{sources}],
            format = 'newline_delimited',
            columns = {SPAN_COLUMNS},
            ignore_errors = true,
            filename = true
        )
        where span_id is not null and {agent}
        group by all
        having day between ? and ? and book_id <> '' and not starts_with(book_id, '.')
        order by day, book_id
    """


class UsageQueries:
    """books/ の下の全部の本の実行と仕事の spans.jsonl を、1 つの問い合わせで読む（#534）。"""

    def __init__(self, books_dir: Path) -> None:
        self.books_dir = books_dir.resolve()

    def daily(self, window: UsageWindow) -> list[DailyUsage]:
        patterns = [("*", "runs", "*", "spans.jsonl"), ("*", "jobs", "*", "spans.jsonl")]
        present = [pattern for pattern in patterns if any(self.books_dir.glob("/".join(pattern)))]
        if not present:
            return []
        globs = [
            self.books_dir.joinpath(*pattern).as_posix().replace("'", "''") for pattern in present
        ]
        connection = open_reader(self.books_dir)
        try:
            cursor = connection.execute(
                daily_usage_sql(globs),
                [
                    window.utc_offset_minutes * 60,
                    window.since.isoformat(),
                    window.until.isoformat(),
                ],
            )
            names = [column[0] for column in cursor.description]
            rows = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
        finally:
            connection.close()
        return [
            DailyUsage(
                date=row["day"],
                book_id=row["book_id"],
                agent_calls=int(row["agent_calls"]),
                cost_usd=float(row["cost_usd"]),
                input_tokens=int(row[semconv.INPUT_TOKENS]),
                output_tokens=int(row[semconv.OUTPUT_TOKENS]),
                cache_read_tokens=int(row[semconv.CACHE_READ_TOKENS]),
                cache_creation_tokens=int(row[semconv.CACHE_CREATION_TOKENS]),
            )
            for row in rows
        ]
