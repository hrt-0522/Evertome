"""チャット欄の 1 ターンの形（構造化した出力）。

- message：あなたへの答え
- questions：聞き返し（選択肢。要件定義と同じ形）
- proposals：修正項目の案（「修正」のページでだけ出す）
"""

from dataclasses import dataclass, field
from typing import Any

from textbook_creator.book.requirements.model import Question


@dataclass(frozen=True)
class Proposal:
    pages: tuple[str, ...]
    problem: str
    location: str = ""
    request: str = ""

    def to_json(self) -> dict[str, Any]:
        return {
            "pages": list(self.pages),
            "problem": self.problem,
            "location": self.location,
            "request": self.request,
        }

    @staticmethod
    def from_json(data: dict[str, Any]) -> "Proposal":
        return Proposal(
            pages=tuple(str(page) for page in data.get("pages") or ()),
            problem=str(data.get("problem", "")),
            location=str(data.get("location", "")),
            request=str(data.get("request", "")),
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
                        "pages": {"type": "array", "items": page_item, "minItems": 1},
                        "location": {"type": "string"},
                        "problem": {"type": "string"},
                        "request": {"type": "string"},
                    },
                    "required": ["pages", "location", "problem", "request"],
                },
            },
        },
        "required": ["message", "questions", "proposals"],
    }
