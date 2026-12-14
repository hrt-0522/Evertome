"""公開に出ている本を、あとから採点する流れを組む（#343。docs/design/evaluation.md の移り方 3）。

生成・配布・評価の 3 つを知ってよいのは entrypoints だけ。

1. 配布：公開の先（本番 / テスト公開）に今出ているリリースと、本のバージョンを読む
2. 生成：約束 4 で、その本のバージョンの章を読む
   （application/artifacts.py。作業中のファイルは読まない）
3. 評価：物差しの項目ごとに採点役で採点し、約束 3 の評価の記録にする（evaluation/）
4. 観測：記録を OpenTelemetry の出来事として出す（送り先は entrypoints/telemetry.py）

採点は本を変えない。ループが動いていても止めずに採点できる。採点の 1 回は評価の基盤の置き場
（books/.evaluations/）に残す（#346）。

LLM の採点役（#346）：本人の決定（2026-12-11）で、本番と同じサブスク（アプリのログイン）で、
押したときだけ動かす。評価の基盤は LLM に聞く口（Judge）しか知らず、ここで生成と同じ Claude の呼び方
（adapters/claude/dialog.py。ログインは adapters/claude/login.py）につなぐ。

公開の条件（#321）：「公開」で上げる前に、テスト公開に出ている本のバージョンの進み具合（関門を通った章・
脇に置いた章・仕上げ）と機械の採点を並べる。最初は見せるだけで、公開は止めない。画面を開くたびに
測り直すので、この採点は観測には出さない（出すのは :evaluate を押したとき）。

実験の本（#536、ADR 0096・0098）：公開しないので、公開の先は見ずに、最新の記録のバージョン
（本ごとの git の HEAD）を採点する。記録の target は experiment、release_id は空。採点役には
章の本文だけを渡し、書き手のモデルや組み合わせの名前は見せない。
"""

import asyncio
import tempfile
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evertome.contracts.artifacts import BookVersionProgress
from evertome.contracts.evaluation import EvaluationResult, ScoreLabel
from evertome.delivery.application.deployments import Delivery, current_release
from evertome.delivery.domain.publishing import TARGET_LABELS, PublishTarget
from evertome.evaluation.adapters.artifacts import ArtifactChapterReader
from evertome.evaluation.adapters.telemetry import OpenTelemetrySink
from evertome.evaluation.application.grading import evaluator_version, grade_book_version
from evertome.evaluation.domain.llm import LLM_RUBRIC, LlmGrader
from evertome.evaluation.domain.machine import MACHINE_RUBRIC, MachineGrader
from evertome.evaluation.domain.ports import Grader, JudgeError, ResultSink
from evertome.evaluation.domain.rubric import Rubric
from evertome.evaluation.domain.runs import (
    EvaluationRun,
    RunStore,
    ScorePoint,
    ScoreTrendQuery,
    score_trend,
)
from evertome.generation.application.artifacts import BookArtifactReader
from evertome.generation.domain.book import Book
from evertome.generation.domain.models import PRODUCTION
from evertome.generation.domain.ports import AgentDialog, BookVersioning, DialogRequest

# LLM の採点役の 1 章あたりのターンの上限（道具は使わず、答えの形を返すだけ）
JUDGE_MAX_TURNS = 4


@dataclass(frozen=True)
class Evaluations:
    """評価の基盤の部品（bootstrap.py の make_evaluations）。

    store は採点の記録の置き場、dialog は LLM の採点役が使う Claude（アプリのログイン）。
    dialog がなければ LLM の採点はできない（テストや、画面のない使い方）。
    """

    store: RunStore
    logs_dir: Path  # LLM の採点役のセッションのログ
    dialog: AgentDialog | None = None
    # 点の推移を読む問い合わせ（DuckDB。#506）。なければ store から Python で読む
    trends: ScoreTrendQuery | None = None

    def score_trend(self, book_id: str) -> list[ScorePoint]:
        if self.trends is not None:
            return self.trends.score_trend(book_id)
        return score_trend(self.store.runs(book_id))


class LlmUnavailableError(Exception):
    """LLM の採点役を動かす Claude がつながっていない。"""


def evaluate_with_llm(
    evaluations: Evaluations,
    delivery: Delivery,
    open_versioning: Callable[[str], BookVersioning | None],
    book: Book,
    target: PublishTarget = PublishTarget.PRODUCTION,
    sink: ResultSink | None = None,
) -> "PublishedEvaluation":
    """公開の先に出ている本を LLM の採点役で採点して残す（利用枠を使う。押したときだけ）。"""
    if evaluations.dialog is None:
        raise LlmUnavailableError("LLM の採点役を動かす Claude がつながっていません")
    log_dir = evaluations.logs_dir / book.id / uuid.uuid4().hex
    judge = ClaudeJudge(log_dir, evaluations.dialog)
    return evaluate_published_book(
        delivery,
        open_versioning,
        book,
        target,
        grader=LlmGrader(judge, LLM_RUBRIC),
        rubric=LLM_RUBRIC,
        sink=sink,
        store=evaluations.store,
    )


class NothingPublishedError(Exception):
    """採点する公開の先に、まだ何も出ていない（実験の本なら、まだ記録がない）。"""


# 実験の本を採点したときの記録の target（公開の先ではない）
EXPERIMENT_TARGET = "experiment"


@dataclass(frozen=True)
class PublishedEvaluation:
    """公開の先に出ている本を 1 回採点した結果。"""

    target: str  # 公開の先（production・preview）か、実験の本なら experiment
    release_id: str
    book_version: str
    rubric: str
    evaluator_version: str
    results: list[EvaluationResult]
    run_id: str = ""


def version_to_grade(
    delivery: Delivery,
    open_versioning: Callable[[str], BookVersioning | None],
    book: Book,
    target: PublishTarget,
) -> tuple[str, str, str]:
    """採点する（target の名前, リリース, 本のバージョン）。なければ NothingPublishedError。"""
    if book.experiment:
        versioning = open_versioning(book.id)
        head = versioning.head() if versioning is not None else None
        if head is None:
            raise NothingPublishedError("実験の本に、まだ記録されたバージョンがありません")
        return EXPERIMENT_TARGET, "", head
    label = TARGET_LABELS[target]
    deployment = current_release(delivery, book.publish_slug, target) if book.publish_slug else None
    if deployment is None:
        raise NothingPublishedError(f"{label}に出ている本がありません（先に{label}してください）")
    return target.value, deployment.release_id, deployment.book_version


def experiment_books(books: list[Book], problem_set: str) -> list[Book]:
    """その問題のセットから作った実験の本（ID の順）。"""
    return sorted(
        (book for book in books if book.experiment and book.problem_set == problem_set),
        key=lambda book: book.id,
    )


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def evaluate_published_book(
    delivery: Delivery,
    open_versioning: Callable[[str], BookVersioning | None],
    book: Book,
    target: PublishTarget = PublishTarget.PRODUCTION,
    grader: Grader | None = None,
    rubric: Rubric = MACHINE_RUBRIC,
    sink: ResultSink | None = None,
    store: RunStore | None = None,
) -> "PublishedEvaluation":
    """公開の先に今出ている本のバージョンを、章ごとに採点する。

    公開用の名前がないか、その公開の先に何も出ていなければ NothingPublishedError。
    実験の本は、公開の先の代わりに最新の記録のバージョンを採点する（target は見ない）。
    """
    graded_target, release_id, book_version = version_to_grade(
        delivery, open_versioning, book, target
    )
    grader = grader or MachineGrader()
    reader = ArtifactChapterReader(BookArtifactReader(open_versioning))
    started_at = now_iso()
    results = grade_book_version(
        reader, grader, rubric, sink or OpenTelemetrySink(), book.id, book_version
    )
    evaluation = PublishedEvaluation(
        target=graded_target,
        release_id=release_id,
        book_version=book_version,
        rubric=rubric.name,
        evaluator_version=evaluator_version(grader, rubric),
        results=results,
        run_id=uuid.uuid4().hex,
    )
    if store is not None:
        store.append(
            EvaluationRun(
                id=evaluation.run_id,
                book_id=book.id,
                target=evaluation.target,
                release_id=evaluation.release_id,
                book_version=evaluation.book_version,
                rubric=evaluation.rubric,
                evaluator_version=evaluation.evaluator_version,
                started_at=started_at,
                finished_at=now_iso(),
                results=tuple(results),
            )
        )
    return evaluation


class ClaudeJudge:
    """評価の基盤の Judge を、アプリのログイン（本番と同じサブスク）で動く Claude につなぐ。

    道具は使わせず、決めた形の答えだけを返させる。セッションのログは log_dir に章ごとに残す。
    """

    def __init__(
        self,
        log_dir: Path,
        dialog: AgentDialog,
        model: str = PRODUCTION["external_grader"],
    ) -> None:
        self.log_dir = log_dir
        self.dialog = dialog
        self._model = model
        self.calls = 0

    @property
    def model(self) -> str:
        return self._model

    def ask(self, instructions: str, prompt: str, output_schema: dict[str, Any]) -> dict[str, Any]:
        self.calls += 1
        self.log_dir.mkdir(parents=True, exist_ok=True)
        log_path = self.log_dir / f"judge-{self.calls:03d}.jsonl"
        with tempfile.TemporaryDirectory(prefix="evertome-judge-") as workspace:
            request = DialogRequest(
                system_prompt=instructions,
                allowed_tools=[],
                model=self._model,
                max_turns=JUDGE_MAX_TURNS,
                cwd=Path(workspace),
                output_schema=output_schema,
            )
            reply = asyncio.run(self.dialog(prompt, request, log_path))
        if reply.status == "unavailable":
            raise JudgeError("利用枠の上限です。戻ってからもう一度採点してください")
        if reply.status != "ok" or not isinstance(reply.structured_output, dict):
            raise JudgeError(
                reply.error_message or f"LLM の採点役が答えませんでした（{reply.status}）"
            )
        return reply.structured_output


class DiscardingSink:
    """結果をどこにも出さない（公開の条件を画面に見せるときの採点）。"""

    def emit(self, results: list[EvaluationResult]) -> None:
        return None


@dataclass(frozen=True)
class CriterionSummary:
    """物差しの項目 1 つの、本全体のまとめ。"""

    name: str
    description: str
    passed: int  # 合格した章の数
    graded: int  # 点が付いた章の数（採点できなかった章は入らない）
    average: float | None  # 点の平均（0〜1）


@dataclass(frozen=True)
class PublishConditions:
    """テスト公開に出ている本のバージョンの、公開の条件。"""

    release_id: str
    book_version: str
    progress: BookVersionProgress
    rubric: str
    evaluator_version: str
    criteria: list[CriterionSummary]


def summarize_criteria(rubric: Rubric, results: list[EvaluationResult]) -> list[CriterionSummary]:
    summaries = []
    for criterion in rubric.criteria:
        scored = [
            result
            for result in results
            if result.name == criterion.name and result.score_value is not None
        ]
        values = [result.score_value for result in scored if result.score_value is not None]
        summaries.append(
            CriterionSummary(
                name=criterion.name,
                description=criterion.description,
                passed=sum(result.score_label is ScoreLabel.PASS for result in scored),
                graded=len(scored),
                average=round(sum(values) / len(values), 3) if values else None,
            )
        )
    return summaries


def publish_conditions(
    delivery: Delivery,
    open_versioning: Callable[[str], BookVersioning | None],
    book: Book,
) -> PublishConditions | None:
    """「公開」で上げるもの（テスト公開に今出ているもの）の条件。テスト公開に何もなければ None。"""
    try:
        evaluation = evaluate_published_book(
            delivery, open_versioning, book, PublishTarget.PREVIEW, sink=DiscardingSink()
        )
    except NothingPublishedError:
        return None
    progress = BookArtifactReader(open_versioning).progress(book.id, evaluation.book_version)
    return PublishConditions(
        release_id=evaluation.release_id,
        book_version=evaluation.book_version,
        progress=progress,
        rubric=evaluation.rubric,
        evaluator_version=evaluation.evaluator_version,
        criteria=summarize_criteria(MACHINE_RUBRIC, evaluation.results),
    )
