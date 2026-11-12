"""要件書の形（JSON Schema）と、決まった手順の検査。"""

from typing import Any

from textbook_creator.application.models import MODELS
from textbook_creator.application.phases.requirements.model import IntakeSpec
from textbook_creator.application.phases.requirements.prompts import INTERVIEWER, RESEARCHER
from textbook_creator.application.phases.requirements.simulated import simulated_turn

TEXT = {"type": "string"}


LIST = {"type": "array", "items": {"type": "string"}}


SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {**TEXT, "title": "本の仮の題"},
        "theme": {**TEXT, "title": "テーマ", "description": "何についての本か（1〜2 文）"},
        "audience": {**TEXT, "title": "読者"},
        "prerequisites": {**TEXT, "title": "前提知識"},
        "goals": {**LIST, "title": "読み終えてできること"},
        "in_scope": {**LIST, "title": "扱う範囲"},
        "out_of_scope": {**LIST, "title": "扱わない範囲"},
        "volume": {**TEXT, "title": "分量"},
        "format": {**TEXT, "title": "形式"},
        "style": {"type": "string", "enum": ["です・ます", "だ・である"], "title": "文体"},
        "sources_policy": {**TEXT, "title": "根拠にする資料の方針"},
        "platforms": {**LIST, "title": "扱う製品・バージョン"},
        "done_definition": {**TEXT, "title": "完成の条件"},
        "constraints": {**LIST, "title": "そのほかの決まり"},
    },
    "required": [
        "title",
        "theme",
        "audience",
        "goals",
        "in_scope",
        "volume",
        "style",
        "sources_policy",
        "done_definition",
    ],
}


def validate(draft: dict[str, Any]) -> list[str]:
    """必須の項目は graphloop が見る。ここは中身の決まりだけを見る。"""
    problems = []
    goals = draft.get("goals") or []
    if goals and not 2 <= len(goals) <= 8:
        problems.append("「読み終えてできること」は 2〜8 個にしてください")
    in_scope = {item.strip() for item in draft.get("in_scope") or []}
    out_of_scope = {item.strip() for item in draft.get("out_of_scope") or []}
    overlap = sorted(in_scope & out_of_scope)
    if overlap:
        problems.append("扱う範囲と扱わない範囲の両方にある：" + "、".join(overlap))
    if draft.get("in_scope") is not None and len(in_scope) < 3:
        problems.append("「扱う範囲」は 3 つ以上書いてください（章立ての材料になります）")
    return problems


SPEC = IntakeSpec(
    title="要件書",
    schema=SCHEMA,
    instructions=INTERVIEWER,
    validate=validate,
    model=MODELS["requirements"],
    research_instructions=RESEARCHER,
    research_model=MODELS["research"],
    simulated_turn=simulated_turn,
    first_message=(
        "どんな技術書を作りますか。テーマと、読んでほしい人をざっくり書いてください。"
        "（例：AI エージェントを本番で動かしたいエンジニア向けの教科書）"
    ),
)
