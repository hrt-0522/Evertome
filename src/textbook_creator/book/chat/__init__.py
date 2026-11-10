"""画面の右のチャット欄（design.md 15.3）。

どのページでも、Textbook Creator の使い方を説明する。「修正」のページでは、修正の聞き取り役も兼ね、
修正項目の案を返す。案はあなたが「修正項目にする」を押したときだけ、採用の修正項目になる。

- model.py：1 ターンの形（メッセージ・聞き返し・修正項目の案）
- context.py：答えるたびに渡す、本の今の状態とドキュメントの場所
- prompts.py：チャットのエージェントへの指示
- turn.py：1 ターンを動かす・案を修正項目にする
- simulated.py：作り物で動かすときの答え

エージェントは読む道具（Read・Glob・Grep）だけを持つ。原稿・設定・修正項目を書き換えず、
画面のボタンを押す代わりもしない。会話は本ごとに <本>/chat/ に残す。
"""

from textbook_creator.book.chat.store import ChatStore
from textbook_creator.book.chat.turn import ChatError, ChatTurnRunner

__all__ = ["ChatError", "ChatStore", "ChatTurnRunner"]
