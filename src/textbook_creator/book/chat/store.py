"""チャット欄の置き場（<本>/chat/）。会話の形は要件定義と同じ（ConversationStore）。"""

from typing import Any

from textbook_creator.book.requirements.store import ConversationStore
from textbook_creator.book.workspace import BookPaths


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
