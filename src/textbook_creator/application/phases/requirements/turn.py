"""要件定義の 1 ターンを動かす。

あなたの答えを会話に足し、エージェントに「次に聞くことと、下書きへの足し」を
構造化した出力で返させる。下書きは足しを重ねて保存し、検査の結果を付けて返す。
調べ物は調査エージェント（サブエージェント）に任せる。
"""

import json
from typing import Any

from claude_agent_sdk import AgentDefinition, ClaudeAgentOptions

from textbook_creator.adapters.claude.session import SessionRunner, run_session
from textbook_creator.adapters.storage.conversations import IntakeStore
from textbook_creator.application.phases.requirements.model import (
    IntakeSpec,
    IntakeState,
    TurnResult,
    required_problems,
    turn_schema,
)

PROTOCOL = """\
## 対話のしかた（画面の決まり）

あなたは画面の向こうの人と、要件書を作るために対話しています。毎回、次の形の JSON だけを返します。
- message：人への短いメッセージ（2〜4 文。決まったこと・次に聞く理由）
- questions：次に聞くこと。1 回に 1〜3 個まで。答えやすいように、できるだけ選択肢（kind が single か multiple）にする。選択肢は 2〜6 個。選択肢で聞けないことだけ kind を text にする
- draft_patch：要件書の下書きに足す・直す項目。人が答えたこと、はっきり決まったことだけを書く。推測で埋めない
- ready：必須の項目がすべて決まり、要件書を作れると考えたら true

聞き方：
- 下書きと「検査で足りないと言われていること」を見て、足りない項目から聞く
- 人の答えがあいまいなら、選択肢で絞り込む
- テーマの今の状況（主な話題、公式の資料、バージョン）を知る必要があれば、researcher に調べさせ、その結果から選択肢を作る
- 人が「決めない」と言ったことは、決めないと下書きに書く
"""


class IntakeTurnRunner:
    def __init__(
        self,
        spec: IntakeSpec,
        store: IntakeStore,
        session_runner: SessionRunner = run_session,
        simulate: bool = False,
    ) -> None:
        self.spec = spec
        self.store = store
        self.session_runner = session_runner
        self.simulate = simulate

    def state(self) -> IntakeState:
        draft = self.store.draft()
        busy = self.store.busy_path.exists()
        return IntakeState(
            conversation=self.store.conversation(),
            draft=draft,
            problems=self.problems(draft),
            versions=[version.to_json() for version in self.store.versions()],
            pending_questions=self.store.pending_questions(),
            busy=busy,
            activity=self.store.activity() if busy else None,
            committed=self.store.latest(),
        )

    def problems(self, draft: dict[str, Any]) -> list[str]:
        return required_problems(self.spec.schema, draft) + self.spec.validate(draft)

    def start(self) -> IntakeState:
        """会話がまだなければ、最初の問いかけを置く。"""
        if not self.store.conversation():
            self.store.append("agent", text=self.spec.first_message, questions=[])
        return self.state()

    async def answer(self, answers: dict[str, Any], text: str = "") -> IntakeState:
        """あなたの答え（質問 ID ごとの答えと、自由に書いた文）を受けて、次のターンを動かす。"""
        self.store.append("user", answers=answers, text=text)
        self.store.busy_path.parent.mkdir(parents=True, exist_ok=True)
        self.store.busy_path.write_text("1")
        try:
            result = await self.next_turn()
        except Exception as error:
            self.store.append("system", text=f"エージェントが答えられませんでした：{error}")
            raise
        finally:
            self.store.busy_path.unlink(missing_ok=True)
        draft = {**self.store.draft(), **result.draft_patch}
        self.store.save_draft(draft)
        self.store.append(
            "agent",
            text=result.message,
            questions=[question.to_json() for question in result.questions],
            draft_patch=result.draft_patch,
            ready=result.ready,
        )
        return self.state()

    def edit_draft(self, draft: dict[str, Any]) -> IntakeState:
        """あなたが下書きを直接直したとき。"""
        known = self.spec.schema.get("properties", {})
        cleaned = {key: value for key, value in draft.items() if key in known}
        self.store.save_draft(cleaned)
        self.store.append("user", text="（下書きを直接直しました）", edited=True)
        return self.state()

    def commit(self) -> dict[str, Any]:
        """検査を通ったときだけ、要件書の版を確定する。"""
        draft = self.store.draft()
        problems = self.problems(draft)
        if problems:
            raise ValueError("要件書がまだ検査を通っていません：" + "／".join(problems))
        return self.store.commit(draft).to_json()

    async def next_turn(self) -> TurnResult:
        conversation = self.store.conversation()
        draft = self.store.draft()
        if self.simulate:
            if self.spec.simulated_turn is None:
                raise ValueError("この領域は要件定義の作り物のセッションを持っていません")
            return self.spec.simulated_turn(conversation, draft)
        options = self.options()
        prompt = self.prompt(conversation, draft)
        outcome = await self.session_runner(prompt, options, self.store.session_log_path())
        if outcome.status != "ok" or not isinstance(outcome.structured_output, dict):
            reason = outcome.error_message or outcome.subtype or outcome.status
            if outcome.status == "unavailable":
                reason = "利用枠の上限です。少し待ってからもう一度答えてください"
            raise RuntimeError(reason)
        return TurnResult.from_json(outcome.structured_output)

    def options(self) -> ClaudeAgentOptions:
        agents = None
        tools = ["WebSearch", "WebFetch"]
        if self.spec.research_instructions:
            agents = {
                "researcher": AgentDefinition(
                    description="テーマの今の状況（主な話題、公式の資料、バージョン）を調べて返す",
                    prompt=self.spec.research_instructions,
                    tools=["WebSearch", "WebFetch"],
                    model=self.spec.research_model,
                )
            }
            tools += ["Task", "Agent"]
        return ClaudeAgentOptions(
            system_prompt=self.spec.instructions + "\n\n" + PROTOCOL,
            allowed_tools=tools,
            agents=agents,
            permission_mode="dontAsk",
            setting_sources=[],
            model=self.spec.model,
            max_turns=self.spec.max_turns,
            cwd=str(self.store.dir),
            output_format={
                "type": "json_schema",
                "schema": turn_schema(self.spec.schema),
            },
        )

    def prompt(self, conversation: list[dict[str, Any]], draft: dict[str, Any]) -> str:
        recent = conversation[-40:]
        return "\n\n".join(
            [
                "## 要件書の形（JSON Schema）",
                json.dumps(self.spec.schema, ensure_ascii=False, indent=1),
                "## 今の下書き",
                json.dumps(draft, ensure_ascii=False, indent=1),
                "## 検査で足りないと言われていること",
                "\n".join(f"- {problem}" for problem in self.problems(draft)) or "（なし）",
                "## これまでの会話（古い順）",
                "\n".join(render_entry(entry) for entry in recent),
                "最後の人の答えを踏まえて、次のターンを JSON で返してください。",
            ]
        )


def render_entry(entry: dict[str, Any]) -> str:
    if entry["role"] == "agent":
        questions = "; ".join(
            f"[{q['id']}] {q['text']}（{' / '.join(q.get('options', []))}）"
            for q in entry.get("questions", [])
        )
        return f"エージェント：{entry.get('text', '')} 質問：{questions or 'なし'}"
    if entry["role"] == "user":
        answers = json.dumps(entry.get("answers", {}), ensure_ascii=False)
        return f"人：答え {answers} {entry.get('text', '')}".strip()
    return f"（{entry.get('text', '')}）"
