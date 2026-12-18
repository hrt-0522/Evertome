"""問題のセットから、モデルの組み合わせごとに実験の本を作る手順（#523、ADR 0096・0098）。

評価の基盤（問題のセット）と生成の基盤（本・要件書・ループ）をつなぐので、組み立ての側に置く。

- 本の ID は x-<セット>-v<バージョン>-<組み合わせ>-<番号>。同じ実験を 2 回作ろうとしたら、
  フォルダを作る前に全部を確かめて断る（半端な実験を残さない）
- 要件書は問題のセットのものをそのまま下書きに置いて確定する（要件定義の会話はしない）
- 実験の本は公開しないので、公開用の名前も控えのリポジトリも作らない（本ごとの git は手元にある）
- start が真なら計画のループを始める。どの本も同じサブスクの利用枠を使う（ADR 0095）
"""

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from evertome.contracts import telemetry as semconv
from evertome.entrypoints import evaluating
from evertome.evaluation.domain.problem_sets import ProblemSet
from evertome.evaluation.domain.runs import EvaluationRun, latest_by_rubric
from evertome.generation.application import books
from evertome.generation.application.app import PLAN_GRAPH
from evertome.generation.application.services import BookServices
from evertome.generation.application.supervisor import Supervisor
from evertome.generation.domain.book import Book, BookMeta, Progress, check_book_id
from evertome.generation.domain.models import LINEUPS, RoleModels, check_lineup, resolve_models
from evertome.generation.domain.ports import BookCatalog
from evertome.observability.adapters.duckdb_queries import SpanQueries

MAX_COPIES = 3


def resolve_models_of(book: Book) -> RoleModels:
    """本の設定から役ごとのモデル（book.json の項目のうち、モデルを決めるものだけを渡す）。"""
    return resolve_models(
        BookMeta(
            experiment=book.experiment,
            model_lineup=book.model_lineup,
            model_snapshot=book.model_snapshot,
        )
    )


class ExperimentExistsError(FileExistsError):
    """同じ実験の本がもうある。"""


@dataclass(frozen=True)
class Experiment:
    problem_set: ProblemSet
    books: tuple[Book, ...]


def experiment_book_id(problem_set: ProblemSet, lineup: str, copy: int) -> str:
    return check_book_id(f"x-{problem_set.id}-v{problem_set.version}-{lineup}-{copy}")


def plan_book_ids(
    problem_set: ProblemSet, lineups: Sequence[str], copies: int
) -> list[tuple[str, str, int]]:
    """（本の ID, 組み合わせ, 番号）の並び。組み合わせの順に、番号を 1 から。"""
    if not 1 <= copies <= MAX_COPIES:
        raise ValueError(f"1 つの組み合わせで作る冊数は 1〜{MAX_COPIES} にしてください")
    if not lineups or len(set(lineups)) != len(lineups):
        raise ValueError("モデルの組み合わせを、重ならないように 1 つ以上選んでください")
    for lineup in lineups:
        check_lineup(lineup)
    return [
        (experiment_book_id(problem_set, lineup, copy), lineup, copy)
        for lineup in lineups
        for copy in range(1, copies + 1)
    ]


def start_experiment(
    catalog: BookCatalog,
    open_book: Callable[[Path], BookServices],
    supervisor: Supervisor,
    problem_set: ProblemSet,
    lineups: Sequence[str],
    copies: int,
    *,
    simulate: bool = False,
    start: bool = True,
    snapshots: Mapping[str, RoleModels] | None = None,
) -> Experiment:
    planned = plan_book_ids(problem_set, lineups, copies)
    if snapshots:
        planned = [
            (
                check_book_id(
                    f"x-{problem_set.id}-v{problem_set.version}-{configuration_id(snapshots[lineup])}-{copy}"
                ),
                lineup,
                copy,
            )
            for _, lineup, copy in planned
        ]
    if len({item[0] for item in planned}) != len(planned):
        raise ValueError("上書き後の構成が重複しています")
    taken = [book_id for book_id, _, _ in planned if catalog.get(book_id) is not None]
    if taken:
        raise ExperimentExistsError("同じ実験の本がもうあります：" + "、".join(taken))
    made = []
    for book_id, lineup, copy in planned:
        book = catalog.create(
            f"{problem_set.requirements.get('title') or problem_set.title}（{lineup}・{copy}）",
            simulate,
            book_id=book_id,
            experiment=True,
            model_lineup=lineup,
            model_snapshot=snapshots[lineup] if snapshots else None,
            problem_set=problem_set.ref,
        )
        services = open_book(book.root)
        books.intake(services, simulate).edit_draft(dict(problem_set.requirements))
        books.commit_requirements(services, simulate)
        if start:
            supervisor.start(book, fresh=True, graph=PLAN_GRAPH)
        made.append(book)
    return Experiment(problem_set, tuple(made))


# ---- 組み合わせごとに比べる表（#524） ----


@dataclass(frozen=True)
class CriterionScore:
    """物差しの項目 1 つの、点の平均（点が付いた章だけで割る）。"""

    rubric: str
    name: str
    average: float | None
    graded: int


@dataclass(frozen=True)
class BookComparison:
    """実験の本 1 冊の、進み具合・使った量・採点。"""

    book_id: str
    model_lineup: str
    writing_model: str
    chapters: int
    passed: int
    set_aside: int  # 上限まで不合格で脇に置いた章（needs_human）
    first_try_passed: int  # 1 回目の試行で関門を通った章
    attempts: int  # 終えた試行の合計
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_creation_tokens: int
    cost_usd: float  # 使った量を API の値段にしたときの目安（サブスクなので実際の支払いではない）
    agent_seconds: float
    wait_seconds: float  # 利用枠などを待った時間
    agent_errors: int
    scored_version: str  # 採点した本のバージョン（採点がなければ空）
    scores: tuple[CriterionScore, ...]


@dataclass(frozen=True)
class LineupComparison:
    """組み合わせ 1 つの、本の数と平均（割合は章を全部の本で足してから割る）。"""

    model_lineup: str
    writing_model: str
    books: int
    passed_ratio: float | None
    first_try_ratio: float | None
    attempts_per_passed: float | None
    input_tokens_mean: float
    output_tokens_mean: float
    cost_usd_mean: float
    agent_seconds_mean: float
    scores: tuple[CriterionScore, ...]


@dataclass(frozen=True)
class ExperimentComparison:
    problem_set: str
    books: tuple[BookComparison, ...]
    lineups: tuple[LineupComparison, ...]


TOTAL_KEYS = {
    "input_tokens": semconv.INPUT_TOKENS,
    "output_tokens": semconv.OUTPUT_TOKENS,
    "cache_read_tokens": semconv.CACHE_READ_TOKENS,
    "cache_creation_tokens": semconv.CACHE_CREATION_TOKENS,
}


def ratio(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator else None


def mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def criterion_scores(runs: Sequence[EvaluationRun]) -> tuple[CriterionScore, ...]:
    """採点の 1 回ずつを、物差しの項目ごとの平均にする（物差し・項目の名前の順）。"""
    values: dict[tuple[str, str], list[float]] = {}
    for run in runs:
        for result in run.results:
            bucket = values.setdefault((run.rubric, result.name), [])
            if result.score_value is not None:
                bucket.append(result.score_value)
    return tuple(
        CriterionScore(rubric, name, mean(found) if found else None, len(found))
        for (rubric, name), found in sorted(values.items())
    )


def compare_book(
    book: Book,
    progress: Progress | None,
    run_totals: Mapping[str, Mapping[str, Any]],
    evaluation_runs: Sequence[EvaluationRun],
) -> BookComparison:
    chapters = progress.chapters if progress is not None else []
    totals = {name: 0 for name in TOTAL_KEYS}
    cost = seconds = waited = 0.0
    errors = 0
    for run in run_totals.values():
        for name, key in TOTAL_KEYS.items():
            totals[name] += int(run.get(key, 0))
        cost += float(run.get("cost_usd", 0.0))
        seconds += float(run.get("seconds", 0.0))
        waited += float(run.get("wait_seconds", 0.0))
        errors += int(run.get("errors", 0))
    latest = latest_by_rubric(
        [run for run in evaluation_runs if run.target == evaluating.EXPERIMENT_TARGET]
    )
    return BookComparison(
        book_id=book.id,
        model_lineup=book.model_lineup,
        writing_model=resolve_models_of(book)["writer"],
        chapters=len(chapters),
        passed=sum(chapter.status == "passed" for chapter in chapters),
        set_aside=sum(chapter.status == "needs_human" for chapter in chapters),
        first_try_passed=sum(
            chapter.status == "passed" and chapter.attempts == 1 for chapter in chapters
        ),
        attempts=sum(chapter.attempts for chapter in chapters),
        **totals,
        cost_usd=cost,
        agent_seconds=seconds,
        wait_seconds=waited,
        agent_errors=errors,
        scored_version=latest[0].book_version if latest else "",
        scores=criterion_scores(latest),
    )


def compare_lineups(
    rows: Sequence[BookComparison], latest_runs: Mapping[str, Sequence[EvaluationRun]]
) -> tuple[LineupComparison, ...]:
    """組み合わせの表（LINEUPS）の順に、組み合わせごとにまとめる。"""
    summaries = []
    for lineup in LINEUPS:
        members = [row for row in rows if row.model_lineup == lineup]
        if not members:
            continue
        chapters = sum(row.chapters for row in members)
        passed = sum(row.passed for row in members)
        runs = [run for row in members for run in latest_runs.get(row.book_id, ())]
        summaries.append(
            LineupComparison(
                model_lineup=lineup,
                writing_model=members[0].writing_model,
                books=len(members),
                passed_ratio=ratio(passed, chapters),
                first_try_ratio=ratio(sum(row.first_try_passed for row in members), chapters),
                attempts_per_passed=ratio(
                    sum(row.attempts for row in members if row.passed), passed
                ),
                input_tokens_mean=mean([row.input_tokens for row in members]),
                output_tokens_mean=mean([row.output_tokens for row in members]),
                cost_usd_mean=mean([row.cost_usd for row in members]),
                agent_seconds_mean=mean([row.agent_seconds for row in members]),
                scores=criterion_scores(runs),
            )
        )
    return tuple(summaries)


def run_totals_in(runs_dir: Path) -> Mapping[str, Mapping[str, Any]]:
    """本の実行ごとの合計（観測の基盤が DuckDB で spans.jsonl をその場で読む。#505）。"""
    return SpanQueries(runs_dir).run_totals() if runs_dir.is_dir() else {}


def compare_experiment(
    problem_set: str,
    books: Sequence[Book],
    open_book: Callable[[Path], BookServices],
    run_totals_of: Callable[[Path], Mapping[str, Mapping[str, Any]]],
    evaluation_runs_of: Callable[[str], Sequence[EvaluationRun]],
) -> ExperimentComparison:
    """問題のセットの実験の本を、1 冊ずつと組み合わせごとに並べる（読むだけ。本を変えない）。"""
    rows = []
    latest_runs: dict[str, list[EvaluationRun]] = {}
    for book in books:
        services = open_book(book.root)
        runs = list(evaluation_runs_of(book.id))
        latest_runs[book.id] = latest_by_rubric(
            [run for run in runs if run.target == evaluating.EXPERIMENT_TARGET]
        )
        rows.append(
            compare_book(
                book, services.progress.progress(), run_totals_of(book.paths.runs_dir), runs
            )
        )
    return ExperimentComparison(problem_set, tuple(rows), compare_lineups(rows, latest_runs))


def configuration_id(models: RoleModels) -> str:
    return hashlib.sha256(json.dumps(asdict(models), sort_keys=True).encode()).hexdigest()[:16]
