"""採点の記録（books/.evaluations/<本>.jsonl）を DuckDB でその場で読む（#506。ADR 0092）。

取り込まない・置き場にしない（その都度メモリの中で開く）。SQL はここに決めて書き、値は引数で渡す。
開くときに記録の置き場だけを許してから、外を読めなくする。読み方は観測の基盤と共通にしない。
"""

from pathlib import Path

import duckdb

from evertome.evaluation.adapters.run_store import JsonlRunStore
from evertome.evaluation.domain.runs import ScorePoint

# 採点の 1 回の枠（EvaluationRun.to_json の形）。結果は項目ごとに並べ直すので JSON のまま読む
RUN_COLUMNS = (
    "{id: 'VARCHAR', book_id: 'VARCHAR', target: 'VARCHAR', release_id: 'VARCHAR',"
    " book_version: 'VARCHAR', rubric: 'VARCHAR', evaluator_version: 'VARCHAR',"
    " started_at: 'VARCHAR', finished_at: 'VARCHAR', results: 'JSON'}"
)

SCORE_TREND_SQL = f"""
    with runs as (
        select * from read_json(
            $path,
            format = 'newline_delimited',
            columns = {RUN_COLUMNS},
            ignore_errors = true
        )
        -- 書きかけの最後の行は、ignore_errors でも空の行として残る
        where id is not null
    ),
    results as (
        select
            runs.id as run_id, rubric, finished_at, book_version,
            item ->> '$.name' as name,
            item ->> '$.score_label' as score_label,
            try_cast(item ->> '$.score_value' as double) as score_value,
            item ->> '$.subject.chapter_id' as chapter_id
        from runs, unnest(cast(results as json[])) as unnested(item)
    )
    select
        run_id, rubric, name, finished_at, book_version,
        count(distinct chapter_id) as chapters,
        count(score_value) as scored,
        count(*) filter (where score_label = 'pass') as passed,
        avg(score_value) as mean_score
    from results
    group by all
    order by finished_at, run_id, name
"""


def open_reader(records_dir: Path) -> duckdb.DuckDBPyConnection:
    """採点の記録の置き場だけを読める DuckDB（メモリの中）。"""
    connection = duckdb.connect(":memory:")
    connection.execute("SET allowed_directories = [?]", [str(records_dir.resolve())])
    connection.execute("SET enable_external_access = false")
    connection.execute("SET lock_configuration = true")
    return connection


class ScoreQueries:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def score_trend(self, book_id: str) -> list[ScorePoint]:
        path = JsonlRunStore(self.root).path_for(book_id)  # 本の ID の書き方を確かめる
        if not path.is_file():
            return []
        connection = open_reader(self.root)
        try:
            rows = connection.execute(SCORE_TREND_SQL, {"path": str(path)}).fetchall()
        finally:
            connection.close()
        points = []
        for row in rows:
            run_id, rubric, name, finished_at, book_version = row[:5]
            chapters, scored, passed, mean_score = row[5:]
            points.append(
                ScorePoint(
                    run_id=run_id,
                    rubric=rubric,
                    name=name,
                    finished_at=finished_at,
                    book_version=book_version,
                    chapters=int(chapters),
                    scored=int(scored),
                    passed=int(passed),
                    mean_score=None if mean_score is None else float(mean_score),
                )
            )
        return points
