from pathlib import Path

import pytest

from evertome.generation.adapters.claude.dialog import ClaudeDialog
from evertome.generation.adapters.claude.session import SessionOutcome
from evertome.generation.adapters.storage.conversations import IntakeStore
from evertome.generation.application.dialog import Question
from evertome.generation.application.phases.requirements.model import IntakeSpec, TurnResult
from evertome.generation.application.phases.requirements.prompts import INTERVIEWER
from evertome.generation.application.phases.requirements.turn import IntakeTurnRunner

SCHEMA = {
    "type": "object",
    "properties": {
        "audience": {"type": "string", "title": "読者"},
        "topics": {"type": "array", "items": {"type": "string"}, "title": "題"},
    },
    "required": ["audience", "topics"],
}


def spec(**overrides) -> IntakeSpec:
    values = dict(
        title="要件書",
        schema=SCHEMA,
        instructions="要件を聞く",
        validate=lambda draft: ["題は 3 本まで"] if len(draft.get("topics", [])) > 3 else [],
        research_instructions="調べる",
    )
    values.update(overrides)
    return IntakeSpec(**values)


class FakeSession:
    def __init__(self, outputs: list[dict]) -> None:
        self.outputs = outputs
        self.calls: list[tuple[str, object]] = []

    async def __call__(self, prompt, options, log_path: Path) -> SessionOutcome:
        self.calls.append((prompt, options))
        return SessionOutcome(
            status="ok",
            log_path=log_path,
            started_at="",
            ended_at="",
            structured_output=self.outputs.pop(0),
        )


async def test_answers_build_the_draft_and_commit_waits_for_the_checks(tmp_path):
    session = FakeSession(
        [
            {
                "message": "読者が決まりました",
                "questions": [
                    {
                        "id": "topics",
                        "text": "題は",
                        "kind": "multiple",
                        "options": ["A", "B"],
                        "allow_other": True,
                    }
                ],
                "draft_patch": {"audience": "現場のエンジニア"},
                "ready": False,
            },
            {
                "message": "決まりました",
                "questions": [],
                "draft_patch": {"topics": ["A", "B"]},
                "ready": True,
            },
        ]
    )
    runner = IntakeTurnRunner(spec(), IntakeStore(tmp_path), dialog=ClaudeDialog(session))
    first = runner.start()
    assert first.conversation[0]["role"] == "agent"
    assert first.problems == ["「読者」が埋まっていません", "「題」が埋まっていません"]

    state = await runner.answer({}, "現場のエンジニア向け")
    assert state.draft == {"audience": "現場のエンジニア"}
    assert state.pending_questions[0]["options"] == ["A", "B"]
    with pytest.raises(ValueError):
        runner.commit()

    state = await runner.answer({"topics": ["A", "B"]})
    assert state.problems == [] and state.to_json()["can_commit"]
    version = runner.commit()
    assert version["number"] == 1
    assert IntakeStore(tmp_path).latest() == {
        "audience": "現場のエンジニア",
        "topics": ["A", "B"],
    }

    prompt, options = session.calls[-1]
    assert "現場のエンジニア" in prompt and '"topics"' in prompt
    assert options.output_format["schema"]["properties"]["draft_patch"]["properties"]
    assert "researcher" in options.agents
    assert options.setting_sources == []


async def test_versions_grow_when_requirements_change(tmp_path):
    runner = IntakeTurnRunner(spec(validate=lambda d: []), IntakeStore(tmp_path))
    runner.edit_draft({"audience": "a", "topics": ["x"], "unknown": 1})
    assert IntakeStore(tmp_path).draft() == {"audience": "a", "topics": ["x"]}
    runner.commit()
    runner.edit_draft({"audience": "b", "topics": ["x"]})
    assert runner.commit()["number"] == 2
    assert [v.number for v in IntakeStore(tmp_path).versions()] == [1, 2]
    assert IntakeStore(tmp_path).latest()["audience"] == "b"


async def test_domain_checks_block_commit(tmp_path):
    runner = IntakeTurnRunner(spec(), IntakeStore(tmp_path))
    runner.edit_draft({"audience": "a", "topics": ["1", "2", "3", "4"]})
    assert runner.state().problems == ["題は 3 本まで"]


async def test_simulated_turns_need_no_model(tmp_path):
    def simulated(conversation, draft):
        return TurnResult(
            "次は題",
            [Question("topics", "題は", "multiple", ("A",))],
            {"audience": "x"},
        )

    runner = IntakeTurnRunner(spec(simulated_turn=simulated), IntakeStore(tmp_path), simulate=True)
    state = await runner.answer({}, "テーマ")
    assert state.draft == {"audience": "x"}
    assert not state.busy


def test_the_interviewer_leaves_how_to_show_things_to_the_planner():
    """見せ方は計画役が考える。道具から聞くと、おまかせの答えで先に決まってしまう（#780）。"""
    assert "図の多さ" not in INTERVIEWER
    rule = next(line for line in INTERVIEWER.splitlines() if "見せ方" in line)
    assert "聞かない" in rule and "著者が自分から" in rule and "constraints" in rule
