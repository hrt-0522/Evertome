"""要件書の形（JSON Schema）と、決まった手順の検査。"""

from typing import Any

from evertome.generation.application.phases.requirements.model import IntakeSpec, Problem
from evertome.generation.application.phases.requirements.prompts import INTERVIEWER, RESEARCHER
from evertome.generation.application.phases.requirements.simulated import simulated_turn
from evertome.generation.domain.models import PRODUCTION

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
        problems.append(Problem("「読み終えてできること」は 2〜8 個にしてください", "goals_count"))
    in_scope = {item.strip() for item in draft.get("in_scope") or []}
    out_of_scope = {item.strip() for item in draft.get("out_of_scope") or []}
    overlap = sorted(in_scope & out_of_scope)
    if overlap:
        items = "、".join(overlap)
        problems.append(
            Problem("扱う範囲と扱わない範囲の両方にある：" + items, "scope_overlap", items=items)
        )
    if draft.get("in_scope") is not None and len(in_scope) < 3:
        problems.append(
            Problem(
                "「扱う範囲」は 3 つ以上書いてください（章立ての材料になります）",
                "in_scope_too_few",
            )
        )
    return problems


# 日本語でない画面のための言い方（#460、ADR 0081）。要件書の中身（値）は本の言語のまま
ENGLISH: dict[str, Any] = {
    "title": "Requirements doc",
    "first_message": (
        "What technical book would you like to make?"
        " Briefly describe the theme and who should read it."
        " (e.g. a textbook for engineers who want to run AI agents in production)"
    ),
    "fields": {
        "title": {"title": "Working title"},
        "theme": {"title": "Theme", "description": "What the book is about (1-2 sentences)"},
        "audience": {"title": "Readers"},
        "prerequisites": {"title": "Prerequisites"},
        "goals": {"title": "What readers can do after reading"},
        "in_scope": {"title": "In scope"},
        "out_of_scope": {"title": "Out of scope"},
        "volume": {"title": "Length"},
        "format": {"title": "Format"},
        "style": {"title": "Writing style"},
        "sources_policy": {"title": "Policy on sources"},
        "platforms": {"title": "Products and versions covered"},
        "done_definition": {"title": "Definition of done"},
        "constraints": {"title": "Other rules"},
    },
    "options": {"style": {"です・ます": "Polite (desu/masu)", "だ・である": "Plain (da/de aru)"}},
    "problems": {
        "missing": "“{{field}}” is empty",
        "goals_count": "Give 2 to 8 items for “What readers can do after reading”",
        "scope_overlap": "In both in scope and out of scope: {{items}}",
        "in_scope_too_few": (
            "Give at least 3 items for “In scope” (they become material for the chapters)"
        ),
    },
}


SPEC = IntakeSpec(
    title="要件書",
    schema=SCHEMA,
    instructions=INTERVIEWER,
    validate=validate,
    model=PRODUCTION["requirements"],
    research_instructions=RESEARCHER,
    research_model=PRODUCTION["research"],
    simulated_turn=simulated_turn,
    first_message=(
        "どんな技術書を作りますか。テーマと、読んでほしい人をざっくり書いてください。"
        "（例：AI エージェントを本番で動かしたいエンジニア向けの教科書）"
    ),
    translations={"en": ENGLISH},
)
