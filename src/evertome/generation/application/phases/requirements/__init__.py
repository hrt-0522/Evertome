"""要件定義（フェーズ 1）：グラフの外で、人と対話して要件書を作る。

- model.py / turn.py：対話の仕組み（下書き、バージョンの確定）。会話・下書き・バージョンの読み書きは
  adapters/storage/conversations.py、質問の形は application/dialog.py
- spec.py：要件書の形と、決まった手順の検査（技術書用）
- prompts.py：要件定義エージェントと調査エージェントへの指示
- simulated.py：作り物で動かすときの対話
"""

from evertome.generation.application.phases.requirements.model import (
    IntakeSpec,
    IntakeState,
    TurnResult,
    patch_schema,
    required_problems,
)
from evertome.generation.application.phases.requirements.turn import IntakeTurnRunner

__all__ = [
    "IntakeSpec",
    "IntakeState",
    "IntakeTurnRunner",
    "TurnResult",
    "patch_schema",
    "required_problems",
]
