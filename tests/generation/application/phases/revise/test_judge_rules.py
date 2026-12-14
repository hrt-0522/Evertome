"""振り分け役は著者に聞かない（#52、#47 の A3）。"""

import pytest
from pydantic import ValidationError

from evertome.generation.application.phases.revise.prompts import JUDGE_RULES, JUDGE_TAIL
from evertome.generation.application.phases.revise.schemas import Judgment


def test_judgment_has_no_question_for_the_author():
    assert "ask" not in Judgment.model_fields
    with pytest.raises(ValidationError):
        Judgment(item_id="r0001", decision="ask", reason="著者が決める")  # type: ignore[arg-type]


def test_judge_rules_decide_book_policy_from_the_requirements():
    rules = JUDGE_RULES + JUDGE_TAIL
    assert "著者に決めてもらう" not in rules
    assert "ask" not in rules
    assert "要件書" in rules and "変更がいちばん小さい" in rules
    assert "言い過ぎない形" in rules  # 著者しか知らない事実は、言い直すか弱める
