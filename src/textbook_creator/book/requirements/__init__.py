"""要件定義（フェーズ 1）：グラフの外で、人と対話して要件書を作る。

- model.py / store.py / turn.py：対話の仕組み（質問と選択肢、下書き、版の確定）
- spec.py：要件書の形と、決まった手順の検査（技術書用）
- prompts.py：要件定義エージェントと調査エージェントへの指示
- simulated.py：作り物で動かすときの対話
"""

from textbook_creator.book.requirements.model import (
    IntakeSpec,
    IntakeState,
    Question,
    TurnResult,
    patch_schema,
    required_problems,
)
from textbook_creator.book.requirements.store import (
    ConversationStore,
    IntakeStore,
    RequirementsVersion,
)
from textbook_creator.book.requirements.turn import IntakeTurnRunner

__all__ = [
    "ConversationStore",
    "IntakeSpec",
    "IntakeState",
    "IntakeStore",
    "IntakeTurnRunner",
    "Question",
    "RequirementsVersion",
    "TurnResult",
    "patch_schema",
    "required_problems",
]
