"""利用枠を使わずにグラフを通しで動かすための、作り物のセッション。

本物の run_session と同じ形（prompt, options, log_path）で呼ばれ、
同じ SessionOutcome を返す。
フック（options.hooks）も本物と同じ順で呼ぶので、道具のスパン・スキルの使用・守るパスの
拒否まで、実際の実行器と同じ経路を通る。グラフの定義を試すときと、ダッシュボードの確認に使う。
"""

import asyncio
import json
import random
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

from claude_agent_sdk import ClaudeAgentOptions, HookInput

from textbook_creator.adapters.claude.session import ModelTurn, SessionOutcome
from textbook_creator.common.files import now_iso

# 構造化した出力を返す役のために、出力を作る関数（options と prompt から dict を返す）
StructuredResponder = Callable[[ClaudeAgentOptions, str], Any]

SIMULATED_MODEL = "simulated"


class SimulatedSession:
    def __init__(
        self,
        responder: StructuredResponder | None = None,
        seconds_per_step: float = 0.4,
        seed: int | None = None,
    ) -> None:
        self.responder = responder
        self.seconds_per_step = seconds_per_step
        self.random = random.Random(seed)

    async def __call__(
        self, prompt: str, options: ClaudeAgentOptions, log_path: Path
    ) -> SessionOutcome:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        started_at = now_iso()
        session_id = str(uuid.uuid4())
        skills = list(options.skills) if isinstance(options.skills, list) else []
        tools = [tool for tool in options.allowed_tools if tool != "Skill"]
        init = {
            "skills": skills,
            "tools": list(options.allowed_tools),
            "model": options.model or SIMULATED_MODEL,
            "permissionMode": options.permission_mode,
        }
        turns: list[ModelTurn] = []
        totals = {
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_input_tokens": 0,
            "cache_creation_input_tokens": 0,
        }

        with log_path.open("w", encoding="utf-8") as log:

            def write(record: dict[str, Any]) -> None:
                record.setdefault("received_at", now_iso())
                log.write(json.dumps(record, ensure_ascii=False) + "\n")
                log.flush()

            write({"type": "SystemMessage", "subtype": "init", "data": init})
            steps = [("Skill", {"skill": name}) for name in skills]
            steps += [
                (self.random.choice(tools), {"note": "simulated"})
                for _ in range(self.random.randint(2, 5))
                if tools
            ]
            for index, (tool_name, tool_input) in enumerate(steps):
                turn = await self.model_turn(index, write)
                turns.append(turn)
                for key in totals:
                    totals[key] += turn.usage.get(key, 0)
                await self.tool_call(options, tool_name, tool_input, write)
            final = await self.model_turn(len(steps), write)
            turns.append(final)
            for key in totals:
                totals[key] += final.usage.get(key, 0)

            structured = (
                self.responder(options, prompt)
                if options.output_format is not None and self.responder
                else None
            )
            result_text = "（作り物のセッション）作業を終えました"
            write(
                {
                    "type": "ResultMessage",
                    "subtype": "success",
                    "result": result_text,
                    "structured_output": structured,
                    "usage": totals,
                }
            )

        input_side = (
            totals["input_tokens"]
            + totals["cache_read_input_tokens"]
            + totals["cache_creation_input_tokens"]
        )
        return SessionOutcome(
            status="ok",
            log_path=log_path,
            started_at=started_at,
            ended_at=now_iso(),
            result_text=result_text,
            structured_output=structured,
            session_id=session_id,
            num_turns=len(turns),
            cost_usd=round(input_side * 0.3e-6 + totals["output_tokens"] * 15e-6, 4),
            usage=totals,
            models=[init["model"]],
            subtype="success",
            init=init,
            turns=turns,
        )

    async def model_turn(self, index: int, write: Callable[[dict], None]) -> ModelTurn:
        first_seen = now_iso()
        await asyncio.sleep(self.seconds_per_step * self.random.uniform(0.6, 1.4))
        usage = {
            "input_tokens": self.random.randint(5, 60),
            "output_tokens": self.random.randint(150, 1800),
            "cache_read_input_tokens": 12_000 + index * self.random.randint(2_000, 6_000),
            "cache_creation_input_tokens": self.random.randint(500, 4_000),
        }
        message_id = f"msg_sim_{uuid.uuid4().hex[:12]}"
        write({"type": "AssistantMessage", "message_id": message_id, "usage": usage})
        return ModelTurn(message_id, SIMULATED_MODEL, first_seen, now_iso(), usage)

    async def tool_call(
        self,
        options: ClaudeAgentOptions,
        tool_name: str,
        tool_input: dict[str, Any],
        write: Callable[[dict], None],
    ) -> None:
        call_id = f"toolu_sim_{uuid.uuid4().hex[:10]}"
        payload = {
            "tool_name": tool_name,
            "tool_input": tool_input,
            "tool_use_id": call_id,
        }
        # SDK のフックの型は TypedDict。本物の SDK と同じ中身の dict を渡し、返ってくる dict を読む
        hook_input = cast(HookInput, payload)
        decision: dict[str, Any] = {}
        for matcher in (options.hooks or {}).get("PreToolUse", []):
            for hook in matcher.hooks:
                output = await hook(hook_input, call_id, {"signal": None})
                decision = cast(dict[str, Any], output) or decision
        denied = decision.get("hookSpecificOutput", {}).get("permissionDecision") == "deny"
        write(
            {
                "type": "ToolUse",
                "name": tool_name,
                "input": tool_input,
                "denied": denied,
            }
        )
        if denied:
            return
        await asyncio.sleep(self.seconds_per_step * self.random.uniform(0.3, 1.6))
        for matcher in (options.hooks or {}).get("PostToolUse", []):
            for hook in matcher.hooks:
                await hook(hook_input, call_id, {"signal": None})
