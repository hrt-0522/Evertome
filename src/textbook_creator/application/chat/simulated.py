"""作り物で動かす本のチャット（エージェントを呼ばずに、画面と流れだけを試す）。

「修正」のページでは、最後の発言をそのまま問題にした案を 1 件返す。
- 発言に修正項目の ID（r0001 など）があれば、今ある項目への案。
  「見送って」があれば decline、なければ retry
- 「書き直して」と章の ID があれば rewrite（最初の章だけ）
- ほかは fix。直すページは、発言に出てきたページの ID（ch01 など）。なければ表紙
"""

import re
from typing import Any

from textbook_creator.application.chat.model import ChatTurn, Proposal
from textbook_creator.application.dialog import Question

ITEM_ID = re.compile(r"(?<![A-Za-z0-9])(r\d{4})(?![0-9])")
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
    item_ids = ITEM_ID.findall(text)
    if item_ids:
        kind = "decline" if "見送って" in text else "retry"
        return ChatTurn(
            message="（作り物の答え）今ある修正項目への案です。よければボタンを押してください。",
            proposals=[
                Proposal(
                    pages=(),
                    problem=text,
                    request="" if kind == "decline" else "（作り物）直し方を書き直した",
                    kind=kind,
                    item_id=item_ids[0],
                )
            ],
        )
    pages = PAGE_ID.findall(text) or ["index"]
    chapters = [page_id for page_id in pages if page_id.startswith("ch")]
    if "書き直して" in text and chapters:
        return ChatTurn(
            message="（作り物の答え）章を書き直す案にしました。",
            proposals=[Proposal(pages=(chapters[0],), problem=text, kind="rewrite")],
        )
    return ChatTurn(
        message="（作り物の答え）修正項目の案にしました。よければ「修正項目にする」を押してください。",
        proposals=[Proposal(pages=tuple(dict.fromkeys(pages)), problem=text, request="（作り物）")],
    )
