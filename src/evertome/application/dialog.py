"""対話の質問の形（要件定義とチャット欄で共通）。"""

from dataclasses import dataclass
from typing import Any, Literal

QuestionKind = Literal["single", "multiple", "text"]


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    kind: QuestionKind = "single"
    options: tuple[str, ...] = ()
    allow_other: bool = True  # 選択肢にない答えを書けるか

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "text": self.text,
            "kind": self.kind,
            "options": list(self.options),
            "allow_other": self.allow_other,
        }

    @staticmethod
    def from_json(data: dict[str, Any]) -> "Question":
        kind = data.get("kind", "single")
        return Question(
            id=str(data["id"]),
            text=str(data["text"]),
            kind=kind if kind in ("single", "multiple", "text") else "single",
            options=tuple(str(option) for option in data.get("options") or ()),
            allow_other=bool(data.get("allow_other", True)),
        )
