"""チャット欄の 1 ターンを動かし、修正項目の案を修正項目にする。"""

import json
from typing import Any

from claude_agent_sdk import ClaudeAgentOptions

from textbook_creator.adapters.claude.session import SessionRunner, run_session
from textbook_creator.adapters.storage.conversations import ChatStore
from textbook_creator.adapters.storage.revisions import RevisionStore
from textbook_creator.application.chat.context import (
    PAGE_LABELS,
    REPOSITORY_ROOT,
    REVISE_PAGE,
    book_state,
    documents_section,
    pages_section,
)
from textbook_creator.application.chat.model import ChatTurn, chat_schema
from textbook_creator.application.chat.prompts import INSTRUCTIONS
from textbook_creator.application.chat.simulated import simulated_turn
from textbook_creator.application.models import MODELS
from textbook_creator.application.revisions import revision_pages
from textbook_creator.domain.layout import BookPaths

READ_TOOLS = ["Read", "Glob", "Grep"]


MAX_TURNS = 30


RECENT_ENTRIES = 30


class ChatError(ValueError):
    """人の操作（案を修正項目にする）が行えない。"""


class ChatTurnRunner:
    def __init__(
        self,
        paths: BookPaths,
        session_runner: SessionRunner = run_session,
        simulate: bool = False,
    ) -> None:
        self.paths = paths
        self.store = ChatStore(paths)
        self.session_runner = session_runner
        self.simulate = simulate

    def state(self) -> dict[str, Any]:
        busy = self.store.busy_path.exists()
        return {
            "conversation": self.store.conversation(),
            "accepted": self.store.accepted_proposals(),
            "pending_questions": self.store.pending_questions(),
            "busy": busy,
            "activity": self.store.activity() if busy else None,
        }

    async def send(self, text: str, answers: dict[str, Any], page: str) -> dict[str, Any]:
        """あなたの発言（または聞き返しへの答え）を受けて、次のターンを動かす。"""
        page = page if page in PAGE_LABELS else "book"
        self.store.append("user", text=text, answers=answers, page=page)
        self.store.busy_path.parent.mkdir(parents=True, exist_ok=True)
        self.store.busy_path.write_text("1")
        try:
            turn = await self.next_turn(page)
        except Exception as error:
            self.store.append("system", text=f"エージェントが答えられませんでした：{error}")
            raise
        finally:
            self.store.busy_path.unlink(missing_ok=True)
        number = sum(1 for entry in self.store.conversation() if entry["role"] == "agent") + 1
        known = {item["id"] for item in revision_pages(self.paths)}
        proposals = []
        if page == REVISE_PAGE:  # 修正のページ以外の案は捨てる（指示でも出さないように言っている）
            for index, proposal in enumerate(turn.proposals, start=1):
                pages = [page_id for page_id in proposal.pages if page_id in known]
                if pages and proposal.problem.strip():
                    proposals.append(
                        {"id": f"c{number:03d}-{index}", **proposal.to_json(), "pages": pages}
                    )
        self.store.append(
            "agent",
            text=turn.message,
            questions=[question.to_json() for question in turn.questions],
            proposals=proposals,
            page=page,
        )
        return self.state()

    def accept(self, proposal_id: str) -> dict[str, Any]:
        """案を修正項目にする（あなたが確かめたので、はじめから採用）。"""
        if proposal_id in self.store.accepted_proposals():
            raise ChatError(f"{proposal_id} はもう修正項目にしてあります")
        try:
            proposal = self.store.find_proposal(proposal_id)
        except KeyError as error:
            raise ChatError(f"案 {proposal_id} がありません") from error
        item = RevisionStore(self.paths).add(
            "chat",
            list(proposal["pages"]),
            proposal["problem"],
            request=proposal.get("request", ""),
            location=proposal.get("location", ""),
        )
        self.store.append(
            "system",
            text=f"案を修正項目 {item.id} にしました（採用）",
            proposal=proposal_id,
            item=item.id,
        )
        return self.state()

    async def next_turn(self, page: str) -> ChatTurn:
        if self.simulate:
            return simulated_turn(self.store.conversation(), page)
        outcome = await self.session_runner(
            self.prompt(page), self.options(), self.store.session_log_path()
        )
        if outcome.status != "ok" or not isinstance(outcome.structured_output, dict):
            reason = outcome.error_message or outcome.subtype or outcome.status
            if outcome.status == "unavailable":
                reason = "利用枠の上限です。少し待ってからもう一度送ってください"
            raise RuntimeError(reason)
        return ChatTurn.from_json(outcome.structured_output)

    def options(self) -> ClaudeAgentOptions:
        page_ids = [page["id"] for page in revision_pages(self.paths)]
        return ClaudeAgentOptions(
            system_prompt=INSTRUCTIONS,
            allowed_tools=READ_TOOLS,
            permission_mode="dontAsk",
            setting_sources=[],
            model=MODELS["chat"],
            max_turns=MAX_TURNS,
            cwd=str(self.paths.root),
            add_dirs=[str(REPOSITORY_ROOT)],
            output_format={"type": "json_schema", "schema": chat_schema(page_ids)},
        )

    def prompt(self, page: str) -> str:
        recent = self.store.conversation()[-RECENT_ENTRIES:]
        role = (
            "あなたは使い方の説明役と、修正の聞き取り役を兼ねます。"
            if page == REVISE_PAGE
            else "あなたは使い方の説明役です（proposals は空にする）。"
        )
        return "\n\n".join(
            [
                f"## 開いているページ\n\n{PAGE_LABELS[page]}。{role}",
                "## 読むドキュメント（答える前に、要るところを読む）\n\n" + documents_section(),
                f"## この本\n\n本のフォルダ：{self.paths.root}\n\n"
                + json.dumps(book_state(self.paths), ensure_ascii=False, indent=1),
                "## この本のページ（修正項目の案で使う ID）\n\n" + pages_section(self.paths),
                "## これまでの会話（古い順）\n\n"
                + "\n".join(render_entry(entry) for entry in recent),
                "最後の人の発言に、JSON で答えてください。",
            ]
        )


def render_entry(entry: dict[str, Any]) -> str:
    if entry["role"] == "agent":
        proposals = "; ".join(
            f"[{proposal['id']}] {','.join(proposal['pages'])}：{proposal['problem']}"
            for proposal in entry.get("proposals") or []
        )
        return f"エージェント：{entry.get('text', '')}" + (f" 案：{proposals}" if proposals else "")
    if entry["role"] == "user":
        answers = entry.get("answers") or {}
        shown = f" 答え {json.dumps(answers, ensure_ascii=False)}" if answers else ""
        return f"人（{PAGE_LABELS.get(entry.get('page', ''), '')}）：{entry.get('text', '')}{shown}"
    return f"（{entry.get('text', '')}）"
