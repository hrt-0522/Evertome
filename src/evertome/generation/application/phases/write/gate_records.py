"""章の関門の判定を、評価の記録（約束 3。contracts/evaluation.py）としても出す（#337）。

関門のノードのスパンの出来事にするので、spans.jsonl と OpenTelemetry の両方に出る。判定の全文は
これまでどおり本のフォルダの周ごとの記録（write/rounds/<章>/）にあり、ここには要約だけを書く。

採点役のバージョンは、判定を左右するものの指紋：検査役なら指示の文面を作る関数、関数の判定なら
その関数のコード。指示や決まりを直せば、バージョンが変わる。
"""

import hashlib
import inspect
from collections.abc import Callable
from typing import Any

from evertome.contracts.evaluation import (
    CONFIG_VERSION,
    EVENT_NAME,
    EvaluationResult,
    EvaluationSubject,
    EvaluatorKind,
    ScoreLabel,
    summarize,
)
from evertome.workflow import NodeContext

# 関門で測るものの名前（物差しの項目）
MACHINE_CHECK = "machine_check"
CONTENT = "content"
CITATIONS = "citations"
CODE_VERIFICATION = "code_verification"
CHAPTER_GATE = "chapter_gate"


def fingerprint(*parts: Callable[..., Any]) -> str:
    """関数のコードの指紋（SHA-256 の頭 12 桁）。"""
    digest = hashlib.sha256()
    for part in parts:
        digest.update(inspect.getsource(part).encode("utf-8"))
    return digest.hexdigest()[:12]


def subject_of(node_context: NodeContext) -> EvaluationSubject:
    context = node_context.context
    return EvaluationSubject(
        book_id=node_context.project_root.name,
        chapter_id=str(context["chapter_id"]),
        attempt=int(context["attempt"]),
        round=int(context["round"]),
        # 実行の頭のスパンと同じ設定のバージョン（組み立てで run_attributes に入れる。#512）
        config_version=node_context.run_attributes.get(CONFIG_VERSION),
    )


def verdict(
    name: str,
    problems: list[str],
    version: str,
    subject: EvaluationSubject,
    missing: bool = False,
) -> EvaluationResult:
    """問題がなければ合格（1）、あれば不合格（0）。判定そのものがなければ人の確認（点なし）。"""
    if missing:
        label, value = ScoreLabel.NEEDS_HUMAN, None
    elif problems:
        label, value = ScoreLabel.FAIL, 0.0
    else:
        label, value = ScoreLabel.PASS, 1.0
    return EvaluationResult(
        name=name,
        score_label=label,
        score_value=value,
        explanation=summarize("；".join(problems)),
        evaluator_kind=EvaluatorKind.GATE,
        evaluator_version=version,
        subject=subject,
    )


def review_verdict(
    name: str, review: dict[str, Any] | None, version: str, subject: EvaluationSubject
) -> EvaluationResult:
    """検査役の判定（周ごとの記録の passed と errors）から。"""
    if review is None:
        return verdict(name, ["判定がない"], version, subject, missing=True)
    errors = [
        str(error.get("problem") or error.get("summary") or error)
        if isinstance(error, dict)
        else str(error)
        for error in review.get("errors", [])
    ]
    if not review.get("passed") and not errors:
        errors = ["合格にしていない"]
    return verdict(name, [] if review.get("passed") else errors, version, subject)


def emit(node_context: NodeContext, results: list[EvaluationResult]) -> None:
    """評価の記録を、ノードのスパンの出来事にする。"""
    for result in results:
        node_context.span.add_event(EVENT_NAME, result.to_attributes())
