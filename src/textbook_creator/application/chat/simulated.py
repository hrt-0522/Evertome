"""作り物で動かす本のチャット（エージェントを呼ばずに、画面と流れだけを試す）。

「修正」のページでは、最後の発言をそのまま問題にした修正項目の案を 1 件返す。
直すページは、発言に出てきたページの ID（ch01 など）。なければ表紙。
"""

import re
from typing import Any

from textbook_creator.application.chat.model import ChatTurn, Proposal
from textbook_creator.application.dialog import Question

PAGE_ID = re.compile(r"(?<![A-Za-z0-9])(ch\d{2}|app[A-Z]|index)(?![A-Za-z0-9])")


def simulated_turn(conversation: list[dict[str, Any]], page: str) -> ChatTurn:
    last = next((entry for entry in reversed(conversation) if entry["role"] == "user"), {})
    text = str(last.get("text", "")).strip()
    if page != "revise":
        return ChatTurn(
            message=f"（作り物の答え）「{text}」について：使い方は docs/manual.md にあります。"
        )
    if not text:
        return ChatTurn(
            message="（作り物の答え）どこを直したいですか。",
            questions=[Question(id="where", text="直したいページは？", options=("ch01", "表紙"))],
        )
    pages = PAGE_ID.findall(text) or ["index"]
    return ChatTurn(
        message="（作り物の答え）修正項目の案にしました。よければ「修正項目にする」を押してください。",
        proposals=[Proposal(pages=tuple(dict.fromkeys(pages)), problem=text, request="（作り物）")],
    )
