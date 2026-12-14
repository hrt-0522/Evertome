"""採点の 1 回（#346）：どの本のどのバージョンを、どの物差しと採点役で採点し、どうだったか。

採点の結果は評価の基盤の置き場に残す（LLM の採点は利用枠を使うので、測り直さずに読み返せるように）。
観測の基盤の置き場（ファイル→DuckDB。docs/design/observability.md）ができたら、そちらへ移す。
"""

from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from evertome.contracts.evaluation import EvaluationResult


@dataclass(frozen=True)
class EvaluationRun:
    id: str
    book_id: str
    target: str  # 採点した公開の先（production・preview）
    release_id: str
    book_version: str
    rubric: str
    evaluator_version: str
    started_at: str  # ISO 8601
    finished_at: str
    results: tuple[EvaluationResult, ...]

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "book_id": self.book_id,
            "target": self.target,
            "release_id": self.release_id,
            "book_version": self.book_version,
            "rubric": self.rubric,
            "evaluator_version": self.evaluator_version,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "results": [result.model_dump(mode="json") for result in self.results],
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "EvaluationRun":
        return cls(
            id=data["id"],
            book_id=data["book_id"],
            target=data["target"],
            release_id=data["release_id"],
            book_version=data["book_version"],
            rubric=data["rubric"],
            evaluator_version=data["evaluator_version"],
            started_at=data["started_at"],
            finished_at=data["finished_at"],
            results=tuple(EvaluationResult.model_validate(item) for item in data["results"]),
        )


@runtime_checkable
class RunStore(Protocol):
    """採点の記録：1 回を後ろに足していく（書き換えない）。"""

    def append(self, run: EvaluationRun) -> None: ...

    def runs(self, book_id: str) -> list[EvaluationRun]:
        """その本の採点の記録（古い順）。"""
        ...


def latest_by_rubric(runs: list[EvaluationRun]) -> list[EvaluationRun]:
    """物差しごとに、いちばん新しい 1 回（物差しの名前の順）。runs は古い順。"""
    latest: dict[str, EvaluationRun] = {}
    for run in runs:
        latest[run.rubric] = run
    return [latest[name] for name in sorted(latest)]


@dataclass(frozen=True)
class ScorePoint:
    """採点の 1 回・物差しの項目 1 つの、本全体のまとめ（点の推移の 1 点。#506）。"""

    run_id: str
    rubric: str
    name: str  # 物差しの項目
    finished_at: str
    book_version: str
    chapters: int  # 採点した章の数
    scored: int  # 点が付いた章の数（needs_human は数えない）
    passed: int  # 合格した章の数
    mean_score: float | None  # 点が付いた章の平均（0〜1）


@runtime_checkable
class ScoreTrendQuery(Protocol):
    """採点の記録を、点の推移として読む問い合わせ（DuckDB。ADR 0092）。"""

    def score_trend(self, book_id: str) -> list[ScorePoint]:
        """その本の採点の 1 回 × 項目ごとのまとめ（終えた順）。"""
        ...


def score_trend(runs: list[EvaluationRun]) -> list[ScorePoint]:
    """採点の記録から点の推移を作る（DuckDB の問い合わせと同じ答え。テストの物差し）。"""
    points = []
    for run in runs:
        by_name: dict[str, list[EvaluationResult]] = {}
        for result in run.results:
            by_name.setdefault(result.name, []).append(result)
        for name, results in by_name.items():
            values = [result.score_value for result in results if result.score_value is not None]
            points.append(
                ScorePoint(
                    run_id=run.id,
                    rubric=run.rubric,
                    name=name,
                    finished_at=run.finished_at,
                    book_version=run.book_version,
                    chapters=len({result.subject.chapter_id for result in results}),
                    scored=len(values),
                    passed=sum(result.score_label == "pass" for result in results),
                    mean_score=sum(values) / len(values) if values else None,
                )
            )
    return sorted(points, key=lambda point: (point.finished_at, point.run_id, point.name))
