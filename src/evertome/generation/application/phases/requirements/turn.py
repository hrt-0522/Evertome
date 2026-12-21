"""要件定義の 1 ターンを動かす。

あなたの答えを会話に足し、エージェントに「次に聞くことと、下書きへの足し」を
構造化した出力で返させる。下書きは足しを重ねて保存し、検査の結果を付けて返す。
調べ物は調査エージェント（サブエージェント）に任せる。
人が画面から置いた資料（試験ガイドの PDF など）は、読める形にして一覧をエージェントに渡す（#71）。
ほかの本の確定した要件書（最新のバージョン）も一覧で渡し、そのバージョンのファイルだけを読めるようにする。
同じ種類の本（資格対策本など）を、前の本と同じ前提で作るため。読むだけで、ほかの本には書かない。
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from evertome.generation.application.phases.requirements.model import (
    IntakeSpec,
    IntakeState,
    TurnResult,
    required_problems,
    turn_schema,
)
from evertome.generation.domain.ports import (
    AgentDialog,
    DialogRequest,
    IntakeRepository,
    ResourceRepository,
    SubAgent,
)
from evertome.generation.domain.resources import Resource

PROTOCOL = """\
## 対話のしかた（画面の決まり）

あなたは画面の向こうの人と、要件書を作るために対話しています。毎回、次の形の JSON だけを返します。
- message：人への短いメッセージ（2〜4 文。決まったこと・次に聞く理由）。「決まったこと」と「次に聞く理由」の間など、話の区切りに空行（改行 2 つ）を入れる。並べるものが 3 つ以上なら「- 」の箇条書きにする。見出し（#）や表は使わない
- questions：次に聞くこと。1 回に 1〜3 個まで。答えやすいように、できるだけ選択肢（kind が single か multiple）にする。選択肢は 2〜6 個。選択肢で聞けないことだけ kind を text にする
- draft_patch：要件書の下書きに足す・直す項目。人が答えたこと、はっきり決まったことだけを書く。推測で埋めない
- ready：必須の項目がすべて決まり、要件書を作れると考えたら true

聞き方：
- 下書きと「検査で足りないと言われていること」を見て、足りない項目から聞く
- 人の答えがあいまいなら、選択肢で絞り込む
- テーマの今の状況（主な話題、公式の資料、バージョン）を知る必要があれば、researcher に調べさせ、その結果から選択肢を作る
- 人が「決めない」と言ったことは、決めないと下書きに書く

資料（人が画面の「資料」から置いたファイル。一覧は毎回の依頼の「置かれた資料」にある）：
- 資料を根拠にするときは、そのターンで Read で開いてから使う。読む場所は一覧に書いてある
- 開けなかった資料、まだ開いていない資料について、記憶や推測で中身を答えない。開けなかった・見ていないと書き、人に頼む
- 公式の資料がログインの先などで取りに行けないときは、何を置いてほしいか（題・バージョン・入手先）を示し、画面の「資料」に置いてもらう
- 資料が置かれたら、バージョン・日付・対象が求めているものと合うかを確かめ、違えば伝える
- 資料を根拠にしたら、下書きにファイル名とバージョンを書く

ほかの本の要件書（一覧は毎回の依頼の「ほかの本の確定した要件書」にある。読むだけで、書き換えない）：
- 人が「前の本と同じ前提で」などと言ったら、一覧からその本を選び、そのターンで Read で開いてから使う。どの本か決められなければ、一覧の名前を選択肢にして聞く
- 開いていない要件書の中身を、記憶や推測で答えない
- そのまま下書きに写さない。項目ごとに「そのまま使う／この本に合わせて直す」を人に確かめる
- 前の本の要件書を元にしたら、下書きに本の名前とバージョンを書く
"""


MAX_RESOURCE_BYTES = 100 * 1024 * 1024  # 置ける資料の大きさの上限


NO_RESOURCES = "（なし。人は画面の「資料」から置けます）"


NO_OTHER_REQUIREMENTS = "（なし）"


@dataclass(frozen=True)
class OtherRequirements:
    """ほかの本の、確定した要件書の最新のバージョン。"""

    book_name: str
    number: int  # バージョンの番号
    path: Path  # バージョンのファイル（requirements/versions/v001.json など）
    committed_at: str

    def agent_line(self) -> str:
        """エージェントに渡す、一覧の 1 行。"""
        day = self.committed_at[:10] or "日付不明"
        return f"- {self.book_name}（バージョン {self.number}、{day} に確定）：Read で読む場所 {self.path}"


class IntakeTurnRunner:
    def __init__(
        self,
        spec: IntakeSpec,
        store: IntakeRepository,
        dialog: AgentDialog | None = None,
        simulate: bool = False,
        resources: ResourceRepository | None = None,
        other_requirements: Sequence[OtherRequirements] = (),
    ) -> None:
        self.spec = spec
        # ほかの本の確定した要件書。対話のターンで一覧を渡し、読めるようにする
        self.other_requirements = list(other_requirements)
        self.store = store
        self.resources = resources  # 資料の置き場（なければ、資料は置けない）
        # エージェントとの対話の口（entrypoints/bootstrap.py の open_book が BookServices.dialog に置く）。
        # 作り物で動かすときと、下書きを直す・バージョンを確定するだけのときは要らない
        self.dialog = dialog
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
            resources=[resource.to_json() for resource in self.placed_resources()],
        )

    def placed_resources(self) -> list[Resource]:
        return self.resources.resources() if self.resources else []

    def add_resource(self, name: str, data: bytes) -> IntakeState:
        """人が置いた資料を保存して読める形にし、置いたことを会話に残す。"""
        if self.resources is None:
            raise RuntimeError("この本には資料の置き場がありません")
        if len(data) > MAX_RESOURCE_BYTES:
            limit = MAX_RESOURCE_BYTES // (1024 * 1024)
            raise ValueError(f"ファイルが大きすぎます（{limit} MB まで）")
        resource = self.resources.save(name, data)
        self.store.append(
            "system", text=f"資料を置きました：{resource.name}（{resource.summary()}）"
        )
        return self.state()

    def remove_resource(self, name: str) -> IntakeState:
        """資料を外す。ないときは KeyError。"""
        if self.resources is None:
            raise KeyError(name)
        self.resources.remove(name)
        self.store.append("system", text=f"資料を外しました：{name}")
        return self.state()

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
        """検査を通ったときだけ、要件書のバージョンを確定する。"""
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
        if self.dialog is None:
            raise RuntimeError("エージェントとの対話の口が差し込まれていない")
        request = self.request()

        request = replace(
            request,
            source_question=render_entry(conversation[-1])
            if conversation and conversation[-1]["role"] == "user"
            else "",
        )
        prompt = self.prompt(conversation, draft)
        outcome = await self.dialog(prompt, request, self.store.session_log_path())
        if outcome.status != "ok" or not isinstance(outcome.structured_output, dict):
            reason = outcome.error_message or outcome.subtype or outcome.status
            if outcome.status == "unavailable":
                reason = "利用枠の上限です。少し待ってからもう一度答えてください"
            raise RuntimeError(reason)
        return TurnResult.from_json(outcome.structured_output)

    def request(self) -> DialogRequest:
        subagents = {}
        tools = ["WebSearch", "WebFetch", "Read"]  # Read：置かれた資料を読む（#71）
        if self.spec.research_instructions:
            subagents = {
                "researcher": SubAgent(
                    description="テーマの今の状況（主な話題、公式の資料、バージョン）を調べて返す",
                    prompt=self.spec.research_instructions,
                    tools=["WebSearch", "WebFetch"],
                    model=self.spec.research_model,
                )
            }
            tools += ["Task", "Agent"]
        return DialogRequest(
            system_prompt=self.spec.instructions + "\n\n" + PROTOCOL,
            allowed_tools=tools,
            model=self.spec.model,
            agent_name="requirements",
            max_turns=self.spec.max_turns,
            cwd=self.store.dir,
            # ほかの本の要件書は、バージョンの置き場（versions/）だけを読めるようにする
            add_dirs=sorted({other.path.parent for other in self.other_requirements}),
            output_schema=turn_schema(self.spec.schema),
            subagents=subagents,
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
                "## 置かれた資料",
                "\n".join(resource.agent_line() for resource in self.placed_resources())
                or NO_RESOURCES,
                "## ほかの本の確定した要件書",
                "\n".join(other.agent_line() for other in self.other_requirements)
                or NO_OTHER_REQUIREMENTS,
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
