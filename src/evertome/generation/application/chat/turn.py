"""チャット欄の 1 ターンを動かし、修正項目の案を修正項目にする。"""

import json
from typing import Any

from evertome.generation.application.chat.context import (
    MANUAL_DIR,
    PAGE_LABELS,
    REVISE_PAGE,
    book_state,
    documents_section,
    pages_section,
)
from evertome.generation.application.chat.model import ITEM_ACTIONS, ChatTurn, Proposal, chat_schema
from evertome.generation.application.chat.prompts import INSTRUCTIONS
from evertome.generation.application.chat.simulated import simulated_turn
from evertome.generation.application.dialog import Question
from evertome.generation.application.revisions import revision_pages
from evertome.generation.application.services import BookServices
from evertome.generation.domain.models import PRODUCTION
from evertome.generation.domain.ports import AgentDialog, DialogRequest
from evertome.generation.domain.revisions import RevisionError, can_rewrite

READ_TOOLS = ["Read", "Glob", "Grep"]


MAX_TURNS = 30


RECENT_ENTRIES = 30


# チャットの案でやり直せる状態（要確認と、人が候補に戻した項目）
RETRYABLE = ("needs_human", "candidate")


class ChatError(ValueError):
    """人の操作（案を修正項目にする）が行えない。"""


class ProposalMissingError(ChatError):
    """その ID の案が会話にない。"""


class ProposalAlreadyAcceptedError(ChatError):
    """その案はもう修正項目にしてある。"""


def answer_value(value: Any) -> str | list[str]:
    """聞き返しへの答え：文字か、文字の並び（いくつも選ぶ問い）。"""
    if isinstance(value, list):
        return [str(part) for part in value]
    return str(value)


def conversation_entry(entry: dict[str, Any]) -> dict[str, Any]:
    """会話の記録の 1 行を、画面と API に返す形にそろえる。

    記録には、前のバージョンが書いた形（案に種類がない、ページがない など）も残っているので、
    知っている項目だけを、決まった形に直して返す。
    """
    page = entry.get("page")
    return {
        "role": entry["role"],
        "time": str(entry.get("time", "")),
        "text": str(entry.get("text") or ""),
        "page": page if page in PAGE_LABELS else None,
        "questions": [
            Question.from_json(question).to_json() for question in entry.get("questions") or []
        ],
        "answers": {
            str(key): answer_value(value) for key, value in (entry.get("answers") or {}).items()
        },
        "proposals": [
            {"id": str(proposal.get("id", "")), **Proposal.from_json(proposal).to_json()}
            for proposal in entry.get("proposals") or []
        ],
        "proposal": entry.get("proposal"),
        "item": entry.get("item"),
    }


class ChatTurnRunner:
    def __init__(
        self,
        services: BookServices,
        dialog: AgentDialog | None = None,
        simulate: bool = False,
    ) -> None:
        self.services = services
        self.paths = services.paths
        self.store = services.chat
        # 渡されなければ、本 1 冊ぶんの差し込み（BookServices.dialog）を使う
        self.dialog = dialog or services.dialog
        self.simulate = simulate

    def state(self) -> dict[str, Any]:
        busy = self.store.busy_path.exists()
        return {
            "conversation": [conversation_entry(entry) for entry in self.store.conversation()],
            "accepted": self.store.accepted_proposals(),
            "pending_questions": [
                Question.from_json(question).to_json()
                for question in self.store.pending_questions()
            ],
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
        proposals = []
        if page == REVISE_PAGE:  # 修正のページ以外の案は捨てる（指示でも出さないように言っている）
            for index, proposal in enumerate(turn.proposals, start=1):
                pages = self.usable_pages(proposal)
                if pages is not None:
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

    def usable_pages(self, proposal: Proposal) -> list[str] | None:
        """案を画面に出すときの直すページ。使えない案は None（捨てる）。

        retry・decline は、指した修正項目がこの本にあるときだけ（ページはその項目のもの）。
        rewrite は章 1 つだけ。fix は、この本にあるページが 1 つ以上。
        """
        if proposal.kind in ITEM_ACTIONS:
            try:
                return list(self.services.revisions.find(proposal.item_id).pages)
            except (KeyError, RevisionError):
                return None
        if not proposal.problem.strip():
            return None
        known = {item["id"] for item in revision_pages(self.services)}
        pages = [page_id for page_id in proposal.pages if page_id in known]
        if proposal.kind == "rewrite":
            return pages if len(proposal.pages) == 1 and pages and can_rewrite(pages[0]) else None
        return pages or None

    def accept(self, proposal_id: str) -> dict[str, Any]:
        """案のとおりにする（あなたが押したので、新しい修正項目ははじめから採用）。"""
        if proposal_id in self.store.accepted_proposals():
            raise ProposalAlreadyAcceptedError(f"{proposal_id} はもう押してあります")
        try:
            proposal = Proposal.from_json(self.store.find_proposal(proposal_id))
        except KeyError as error:
            raise ProposalMissingError(f"案 {proposal_id} がありません") from error
        try:
            item_id, text = self.carry_out(proposal)
        except (KeyError, RevisionError) as error:
            raise ChatError(f"案のとおりにできませんでした：{error}") from error
        self.store.append("system", text=text, proposal=proposal_id, item=item_id)
        return self.state()

    def carry_out(self, proposal: Proposal) -> tuple[str, str]:
        """案を修正項目に反映する。返すのは、修正項目の ID と会話に残す文。"""
        store = self.services.revisions
        if proposal.kind == "retry":
            item = store.find(proposal.item_id)
            if item.status not in RETRYABLE:
                raise RevisionError(f"{item.id} は{item.status_label}なので、やり直せません")
            if proposal.request.strip():
                store.edit(item.id, request=proposal.request)
            store.set_status(item.id, "accepted", f"チャットの案でやり直す：{proposal.problem}")
            return item.id, f"{item.id} を、直し方を書き直してやり直しにしました（採用）"
        if proposal.kind == "decline":
            item = store.set_status(
                proposal.item_id, "declined", f"チャットの案で見送る：{proposal.problem}"
            )
            return item.id, f"{item.id} を見送りにしました"
        item = store.add(
            "chat",
            list(proposal.pages),
            proposal.problem,
            request=proposal.request,
            location=proposal.location,
            kind="rewrite" if proposal.kind == "rewrite" else "fix",
        )
        label = "章を書き直す修正項目" if proposal.kind == "rewrite" else "修正項目"
        return item.id, f"案を{label} {item.id} にしました（採用）"

    async def next_turn(self, page: str) -> ChatTurn:
        if self.simulate:
            return simulated_turn(self.store.conversation(), page)
        outcome = await self.dialog(
            self.prompt(page), self.request(), self.store.session_log_path()
        )
        if outcome.status != "ok" or not isinstance(outcome.structured_output, dict):
            reason = outcome.error_message or outcome.subtype or outcome.status
            if outcome.status == "unavailable":
                reason = "利用枠の上限です。少し待ってからもう一度送ってください"
            raise RuntimeError(reason)
        return ChatTurn.from_json(outcome.structured_output)

    def request(self) -> DialogRequest:
        page_ids = [str(page["id"]) for page in revision_pages(self.services)]
        return DialogRequest(
            system_prompt=INSTRUCTIONS,
            allowed_tools=READ_TOOLS,
            model=PRODUCTION["chat"],
            agent_name="chat",
            source_question=render_entry(self.store.conversation()[-1])
            if self.store.conversation() and self.store.conversation()[-1]["role"] == "user"
            else "",
            max_turns=MAX_TURNS,
            cwd=self.paths.root,
            add_dirs=[MANUAL_DIR],
            output_schema=chat_schema(page_ids),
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
                "## 使い方（答える前に、要るところを読む）\n\n" + documents_section(),
                f"## この本\n\n本のフォルダ：{self.paths.root}\n\n"
                + json.dumps(book_state(self.services), ensure_ascii=False, indent=1),
                "## この本のページ（修正項目の案で使う ID）\n\n" + pages_section(self.services),
                "## これまでの会話（古い順）\n\n"
                + "\n".join(render_entry(entry) for entry in recent),
                "最後の人の発言に、JSON で答えてください。",
            ]
        )


def render_entry(entry: dict[str, Any]) -> str:
    if entry["role"] == "agent":
        proposals = "; ".join(
            f"[{proposal['id']}] {proposal.get('kind', 'fix')}"
            f"{' ' + proposal['item_id'] if proposal.get('item_id') else ''}"
            f" {','.join(proposal['pages'])}：{proposal['problem']}"
            for proposal in entry.get("proposals") or []
        )
        return f"エージェント：{entry.get('text', '')}" + (f" 案：{proposals}" if proposals else "")
    if entry["role"] == "user":
        answers = entry.get("answers") or {}
        shown = f" 答え {json.dumps(answers, ensure_ascii=False)}" if answers else ""
        return f"人（{PAGE_LABELS.get(entry.get('page', ''), '')}）：{entry.get('text', '')}{shown}"
    return f"（{entry.get('text', '')}）"
