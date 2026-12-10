"""右のチャット欄の型（#147）。"""

import re

from pydantic import ConfigDict, Field, model_validator

from textbook_creator.application.chat.context import ChatPage
from textbook_creator.application.chat.model import ProposalKind
from textbook_creator.entrypoints.api.schemas.common import ApiModel
from textbook_creator.entrypoints.api.schemas.dialog import Activity, AnswerValue, Question, Speaker
from textbook_creator.entrypoints.api.schemas.revisions import NOT_BLANK

MESSAGE_TEXT = 20_000


class ChatProposal(ApiModel):
    """修正項目の案（「修正」のページでだけ出す）。押すと :accept で修正項目になる。"""

    id: str
    kind: ProposalKind = Field(
        description="fix・rewrite：新しい修正項目（直す・章を書き直す）。retry・decline：今ある修正項目を"
        "やり直す・見送る"
    )
    item_id: str = Field(description="retry・decline のとき：対象の修正項目（ほかは空）")
    pages: list[str]
    location: str
    problem: str
    request: str


class ChatEntry(ApiModel):
    """会話の 1 行。agent は答えと聞き返しと案、user は発言と答え、system は案を反映した記録。"""

    role: Speaker
    time: str
    text: str
    page: ChatPage | None = Field(description="発言したときに開いていた画面のページ")
    questions: list[Question]
    answers: dict[str, AnswerValue] = Field(description="聞き返しの ID → 答え")
    proposals: list[ChatProposal]
    proposal: str | None = Field(description="system：反映した案の ID")
    item: str | None = Field(description="system：案から作った・変えた修正項目の ID")


class ChatState(ApiModel):
    conversation: list[ChatEntry]
    accepted: dict[str, str] = Field(description="修正項目にした案の ID → 修正項目の ID")
    pending_questions: list[Question] = Field(description="まだ答えていない聞き返し")
    busy: bool = Field(description="エージェントが考えている途中か")
    error: str | None = Field(description="最後のターンが失敗した理由")
    activity: Activity | None = Field(description="考えている途中なら、何をしているか")


class ChatMessageCreate(ApiModel):
    """発言か、聞き返しへの答え（どちらかは要る。約束にも anyOf で書く）。"""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "anyOf": [
                {"required": ["text"], "properties": {"text": {"pattern": NOT_BLANK}}},
                {"required": ["answers"], "properties": {"answers": {"minProperties": 1}}},
            ]
        },
    )

    text: str = Field(default="", max_length=MESSAGE_TEXT)
    answers: dict[str, AnswerValue] = Field(
        default_factory=dict, description="聞き返しの ID → 答え"
    )
    page: ChatPage = Field(default="book", description="今開いている画面のページ")

    @model_validator(mode="after")
    def says_something(self) -> "ChatMessageCreate":
        if not re.search(NOT_BLANK, self.text) and not self.answers:  # 約束の anyOf と同じ決まり
            raise ValueError("何か書いてください")
        return self
