"""対話の置き場。要件定義（<本>/requirements/）と、右のチャット欄（<本>/chat/）で使う。

- conversation.jsonl：会話（エージェントとあなた）。1 行 1 件
- sessions/：エージェントのセッションの生ログ（1 ターン 1 ファイル）
- BUSY：エージェントが考えている最中の印
要件定義だけが持つもの：
- draft.json：要件書の下書き
- versions/v001.json …：確定した版（変えると新しい版が増える）
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from textbook_creator.common.files import append_json_line, now_iso, read_json, write_json_atomic
from textbook_creator.domain.layout import BookPaths


@dataclass(frozen=True)
class RequirementsVersion:
    number: int
    path: Path
    committed_at: str

    def to_json(self) -> dict[str, Any]:
        return {
            "number": self.number,
            "path": str(self.path),
            "committed_at": self.committed_at,
        }


class ConversationStore:
    """会話・セッションの生ログ・考えている最中の印。"""

    agent_label = "エージェント"  # 待ち時間に出す「誰が」の名前

    def __init__(self, directory: Path) -> None:
        self.dir = directory
        self.conversation_path = self.dir / "conversation.jsonl"
        self.sessions_dir = self.dir / "sessions"
        self.busy_path = self.dir / "BUSY"

    def conversation(self) -> list[dict[str, Any]]:
        if not self.conversation_path.exists():
            return []
        lines = self.conversation_path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def append(self, role: str, **content: Any) -> dict[str, Any]:
        entry = {"role": role, "time": now_iso(), **content}
        append_json_line(self.conversation_path, entry)
        return entry

    def pending_questions(self) -> list[dict[str, Any]]:
        """最後のエージェントの発言の質問（まだ答えていないもの）。"""
        for entry in reversed(self.conversation()):
            if entry["role"] == "user":
                return []
            if entry["role"] == "agent":
                return entry.get("questions", [])
        return []

    def session_log_path(self) -> Path:
        count = sum(1 for entry in self.conversation() if entry["role"] == "agent")
        return self.sessions_dir / f"turn-{count + 1:03d}.jsonl"

    def activity(self, limit: int = 8) -> dict[str, Any]:
        """考えている最中のターンで、エージェントが何をしているか（画面の待ち時間に見せる）。

        セッションの生ログ（届いた順に 1 行ずつ書かれる）から、
        道具の呼び出しだけを拾う。
        """
        path = self.session_log_path()
        started_at = None
        steps: list[dict[str, Any]] = []
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue  # 書きかけの行
                started_at = started_at or record.get("received_at")
                if record.get("type") != "AssistantMessage":
                    continue
                for block in record.get("content") or []:
                    step = describe_tool_use(
                        block, record.get("parent_tool_use_id"), self.agent_label
                    )
                    if step:
                        steps.append({"time": record.get("received_at"), **step})
        return {"started_at": started_at, "steps": steps[-limit:], "count": len(steps)}


class IntakeStore(ConversationStore):
    """要件定義の置き場（会話に加えて、下書きと確定した版）。"""

    agent_label = "要件定義"

    def __init__(self, directory: Path) -> None:
        super().__init__(directory)
        self.draft_path = self.dir / "draft.json"
        self.versions_dir = self.dir / "versions"

    def draft(self) -> dict[str, Any]:
        return read_json(self.draft_path) or {}

    def save_draft(self, draft: dict[str, Any]) -> None:
        write_json_atomic(self.draft_path, draft)

    def versions(self) -> list[RequirementsVersion]:
        if not self.versions_dir.exists():
            return []
        result = []
        for path in sorted(self.versions_dir.glob("v*.json")):
            data = read_json(path) or {}
            result.append(
                RequirementsVersion(int(path.stem[1:]), path, data.get("committed_at", ""))
            )
        return result

    def latest(self) -> dict[str, Any] | None:
        versions = self.versions()
        if not versions:
            return None
        return (read_json(versions[-1].path) or {}).get("requirements")

    def commit(self, draft: dict[str, Any]) -> RequirementsVersion:
        versions = self.versions()
        number = versions[-1].number + 1 if versions else 1
        path = self.versions_dir / f"v{number:03d}.json"
        committed_at = now_iso()
        write_json_atomic(
            path,
            {"version": number, "committed_at": committed_at, "requirements": draft},
        )
        self.append("system", text=f"要件書の版 {number} を確定しました", version=number)
        return RequirementsVersion(number, path, committed_at)


def describe_tool_use(
    block: Any, parent: str | None, label: str = "要件定義"
) -> dict[str, str] | None:
    if not isinstance(block, dict) or "name" not in block or "input" not in block:
        return None
    name, given = block["name"], block.get("input") or {}
    who = "調査" if parent else label
    if name == "WebSearch":
        return {"who": who, "what": f"検索：{given.get('query', '')}"}
    if name == "WebFetch":
        return {"who": who, "what": f"読む：{given.get('url', '')}"}
    if name in ("Agent", "Task"):
        return {"who": who, "what": f"調査を頼んだ：{given.get('description', '')}"}
    if name == "Read":
        return {"who": who, "what": f"読む：{Path(str(given.get('file_path', ''))).name}"}
    if name in ("Grep", "Glob"):
        return {"who": who, "what": f"探す：{given.get('pattern', '')}"}
    if name == "StructuredOutput":
        return {"who": who, "what": "答えをまとめた"}
    return {"who": who, "what": name}


class ChatStore(ConversationStore):
    agent_label = "チャット"

    def __init__(self, paths: BookPaths) -> None:
        super().__init__(paths.chat_dir)

    def accepted_proposals(self) -> dict[str, str]:
        """修正項目にした案（案の ID → 修正項目の ID）。会話に残した記録から作る。"""
        return {
            entry["proposal"]: entry["item"]
            for entry in self.conversation()
            if entry["role"] == "system" and entry.get("proposal") and entry.get("item")
        }

    def find_proposal(self, proposal_id: str) -> dict[str, Any]:
        for entry in self.conversation():
            for proposal in entry.get("proposals") or []:
                if proposal.get("id") == proposal_id:
                    return proposal
        raise KeyError(proposal_id)
