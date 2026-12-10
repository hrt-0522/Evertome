"""エージェントとの対話の型（要件定義とチャット欄で共通。#145）。"""

from typing import Literal

from pydantic import Field

from textbook_creator.application.dialog import QuestionKind
from textbook_creator.entrypoints.api.schemas.common import ApiModel

Speaker = Literal["agent", "user", "system"]
# 質問への答え：1 つ選ぶ・自由記入は文字列、いくつも選ぶは文字列の並び
AnswerValue = str | list[str]


class Question(ApiModel):
    """エージェントが人に聞くこと。"""

    id: str
    text: str
    kind: QuestionKind = Field(description="single：1 つ選ぶ、multiple：いくつも選ぶ、text：書く")
    options: list[str]
    allow_other: bool = Field(description="選択肢にない答えを書けるか")


class ActivityStep(ApiModel):
    time: str | None = Field(description="エージェントが道具を呼んだ時刻（ISO 8601）")
    who: str = Field(description="呼んだ役（要件定義・調査 など）")
    what: str = Field(description="何をしたか（検索：… など）")


class Activity(ApiModel):
    """考えている最中のエージェントが、何をしているか（新しいものから数件）。"""

    started_at: str | None
    steps: list[ActivityStep]
    count: int = Field(description="このターンで呼んだ道具の数")
