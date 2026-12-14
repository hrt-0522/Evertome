"""チャット欄の 1 ターンの形（構造化した出力）。

- message：あなたへの答え
- questions：聞き返し（選択肢。要件定義と同じ形）
- proposals：修正項目の案（「修正」のページでだけ出す）。種類は 4 つ（#56）
  - fix：新しい修正項目（直す）。rewrite：章を 1 つ書き直す新しい修正項目
  - retry：今ある修正項目（要確認・候補）を、直し方を書き直して採用し直す
  - decline：今ある修正項目を見送る
"""

from dataclasses import dataclass, field
from typing import Any, Literal, get_args

from evertome.generation.application.dialog import Question

ProposalKind = Literal["fix", "rewrite", "retry", "decline"]
PROPOSAL_KINDS: tuple[str, ...] = get_args(ProposalKind)
# 今ある修正項目に対する案（新しい修正項目は作らない）
ITEM_ACTIONS = ("retry", "decline")


@dataclass(frozen=True)
class Proposal:
    pages: tuple[str, ...]
    problem: str
    location: str = ""
    request: str = ""
    kind: ProposalKind = "fix"
    item_id: str = ""  # retry・decline のとき：対象の修正項目

    def to_json(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "item_id": self.item_id,
            "pages": list(self.pages),
            "problem": self.problem,
            "location": self.location,
            "request": self.request,
        }

    @staticmethod
    def from_json(data: dict[str, Any]) -> "Proposal":
        kind = str(data.get("kind") or "fix")  # 2026-11-18 より前の案には種類がない
        return Proposal(
            pages=tuple(str(page) for page in data.get("pages") or ()),
            problem=str(data.get("problem", "")),
            location=str(data.get("location", "")),
            request=str(data.get("request", "")),
            kind=kind if kind in PROPOSAL_KINDS else "fix",  # type: ignore[arg-type]
            item_id=str(data.get("item_id", "")),
        )


@dataclass
class ChatTurn:
    message: str
    questions: list[Question] = field(default_factory=list)
    proposals: list[Proposal] = field(default_factory=list)

    @staticmethod
    def from_json(data: dict[str, Any]) -> "ChatTurn":
        return ChatTurn(
            message=str(data.get("message", "")),
            questions=[Question.from_json(item) for item in data.get("questions") or []],
            proposals=[Proposal.from_json(item) for item in data.get("proposals") or []],
        )


def chat_schema(page_ids: list[str]) -> dict[str, Any]:
    """1 ターンの形。案の直すページは、この本にあるページだけから選ばせる。"""
    page_item: dict[str, Any] = {"type": "string"}
    if page_ids:
        page_item["enum"] = page_ids
    return {
        "title": "ChatTurn",
        "type": "object",
        "properties": {
            "message": {"type": "string"},
            "questions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "text": {"type": "string"},
                        "kind": {"type": "string", "enum": ["single", "multiple", "text"]},
                        "options": {"type": "array", "items": {"type": "string"}},
                        "allow_other": {"type": "boolean"},
                    },
                    "required": ["id", "text", "kind", "options", "allow_other"],
                },
            },
            "proposals": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "kind": {"type": "string", "enum": list(PROPOSAL_KINDS)},
                        "item_id": {"type": "string"},
                        "pages": {"type": "array", "items": page_item},
                        "location": {"type": "string"},
                        "problem": {"type": "string"},
                        "request": {"type": "string"},
                    },
                    "required": ["kind", "item_id", "pages", "location", "problem", "request"],
                },
            },
        },
        "required": ["message", "questions", "proposals"],
    }
