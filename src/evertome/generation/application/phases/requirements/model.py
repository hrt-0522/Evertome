"""要件定義の対話の形。

エージェントは毎ターン TurnResult を構造化した出力で返す。
- message：あなたへの短いメッセージ
- questions：次に聞くこと（選択肢、複数選択、自由記入）
- draft_patch：要件書の下書きに足す・直す項目（書いたものだけ）
- ready：エージェントから見て、要件書が作れる状態か（決めるのは検査）
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from evertome.generation.application.dialog import Question


@dataclass
class TurnResult:
    message: str
    questions: list[Question] = field(default_factory=list)
    draft_patch: dict[str, Any] = field(default_factory=dict)
    ready: bool = False

    @staticmethod
    def from_json(data: dict[str, Any]) -> "TurnResult":
        return TurnResult(
            message=str(data.get("message", "")),
            questions=[Question.from_json(item) for item in data.get("questions") or []],
            draft_patch=dict(data.get("draft_patch") or {}),
            ready=bool(data.get("ready", False)),
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "message": self.message,
            "questions": [question.to_json() for question in self.questions],
            "draft_patch": self.draft_patch,
            "ready": self.ready,
        }


class Problem(str):
    """検査の結果 1 つ。文（日本語）のまま使え、画面が言い直せるよう code と値も持つ（#460）。"""

    code: str
    values: dict[str, str]

    def __new__(cls, text: str, code: str = "other", **values: str) -> "Problem":
        problem = super().__new__(cls, text)
        problem.code = code
        problem.values = values
        return problem

    def to_json(self) -> dict[str, Any]:
        return {"code": self.code, "values": self.values, "text": str(self)}


def problem_json(problem: str) -> dict[str, Any]:
    """code のない文（古い検査）は other にする。"""
    if isinstance(problem, Problem):
        return problem.to_json()
    return {"code": "other", "values": {}, "text": problem}


Validator = Callable[[dict[str, Any]], list[str]]


# 作り物のセッション：会話の履歴と今の下書きから、次のターンを返す
SimulatedTurn = Callable[[list[dict[str, Any]], dict[str, Any]], TurnResult]


@dataclass(frozen=True)
class IntakeSpec:
    """領域の層が渡す、要件定義の決まり。"""

    title: str  # 画面に出す名前（例：要件書）
    schema: dict[str, Any]  # 要件書の形（JSON Schema。type=object）
    instructions: str  # 要件定義エージェントへの指示（聞き方、項目の意味）
    validate: Validator = lambda draft: []  # 決まった手順の検査（必須の項目は別に見る）
    model: str | None = None
    research_instructions: str | None = None  # 調査エージェントへの指示（None なら置かない）
    research_model: str | None = None
    max_turns: int = 40
    simulated_turn: SimulatedTurn | None = None
    first_message: str = "どんな本を作りたいですか。テーマと、読んでほしい人を教えてください。"
    # 日本語でない画面のための言い方（言語 → title・first_message・fields・options・problems。#460）
    translations: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "schema": self.schema,
            "first_message": self.first_message,
            "translations": self.translations,
        }


@dataclass
class IntakeState:
    """画面に渡す、要件定義の今の状態。"""

    conversation: list[dict[str, Any]]
    draft: dict[str, Any]
    problems: list[str]
    versions: list[dict[str, Any]]
    pending_questions: list[dict[str, Any]]
    busy: bool = False
    activity: dict[str, Any] | None = None  # 考えている最中の道具の呼び出し
    committed: dict[str, Any] | None = None  # いちばん新しい確定したバージョンの中身
    resources: list[dict[str, Any]] = field(default_factory=list)  # 置かれた資料（#71）

    def to_json(self) -> dict[str, Any]:
        return {
            "conversation": self.conversation,
            "draft": self.draft,
            "problems": self.problems,
            "problem_details": [problem_json(problem) for problem in self.problems],
            "can_commit": not self.problems and bool(self.draft),
            "versions": self.versions,
            "pending_questions": self.pending_questions,
            "busy": self.busy,
            "activity": self.activity,
            "committed": self.committed,
            "resources": self.resources,
        }


def required_problems(schema: dict[str, Any], draft: dict[str, Any]) -> list[str]:
    """JSON Schema の required と、空の値を見る（決まった手順の検査）。"""
    problems = []
    properties = schema.get("properties", {})
    for key in schema.get("required", []):
        value = draft.get(key)
        title = properties.get(key, {}).get("title", key)
        if value is None or value == "" or value == [] or value == {}:
            problems.append(Problem(f"「{title}」が埋まっていません", "missing", field=key))
    return problems


def patch_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """下書きに足す項目の形：要件書と同じ項目で、どれも省略できる。"""
    return {
        "type": "object",
        "properties": schema.get("properties", {}),
        "additionalProperties": False,
    }


def turn_schema(schema: dict[str, Any]) -> dict[str, Any]:
    return {
        "title": "IntakeTurn",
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
                        "kind": {
                            "type": "string",
                            "enum": ["single", "multiple", "text"],
                        },
                        "options": {"type": "array", "items": {"type": "string"}},
                        "allow_other": {"type": "boolean"},
                    },
                    "required": ["id", "text", "kind", "options", "allow_other"],
                },
            },
            "draft_patch": patch_schema(schema),
            "ready": {"type": "boolean"},
        },
        "required": ["message", "questions", "draft_patch", "ready"],
    }
