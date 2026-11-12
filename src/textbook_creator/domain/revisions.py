"""修正項目（本のフォルダの revise/items.json）。

入口（画面で足す・チャット・読者のフィードバック・仕上げ・機械の検査）から届いた指摘を
1 か所に並べる。
画面で人が足したもの・チャットで人が確かめたもの・機械の検査の誤りは、はじめから「採用」にする。
読者のフィードバックと仕上げの指摘は「候補」として届き、直すループの振り分け役が 1 件ずつ見て、
決められるものは採用（頼み方を具体的に書き直す）か見送りにし、人が決めるものだけを候補に残す
（design.md 15.2 節）。

書き換えるのは画面のサーバーとループのコードだけ（エージェントには書かせない）。
人が変えられる状態の移り方は ALLOWED_BY_HUMAN に決め、それ以外（直し中・直した・要確認）は
直すループだけが付ける。

ここには項目の形と状態の決まりだけを置く。読み書きは adapters/storage/revisions.py。
"""

from typing import Literal

from pydantic import BaseModel, Field

Source = Literal["human", "chat", "feedback", "check", "finish"]


Status = Literal["candidate", "accepted", "fixing", "fixed", "needs_human", "declined"]


SOURCE_LABELS: dict[str, str] = {
    "human": "あなた",
    "chat": "チャット",
    "feedback": "読者",
    "check": "機械の検査",
    "finish": "仕上げ",
}


STATUS_LABELS: dict[str, str] = {
    "candidate": "候補",
    "accepted": "採用",
    "fixing": "直し中",
    "fixed": "直した",
    "needs_human": "要確認",
    "declined": "見送り",
}


# 人が画面で変えられる状態の移り方（今の状態 → 移れる先）
ALLOWED_BY_HUMAN: dict[str, set[str]] = {
    "candidate": {"accepted", "declined"},
    "accepted": {"candidate", "declined"},
    "needs_human": {"accepted", "declined"},
    "declined": {"candidate"},
    "fixed": {"accepted"},  # 直したが、まだ足りないとき
    "fixing": set(),
}


# 振り分け役が見る候補の出どころ（人の判断が要るかもしれないもの）
JUDGED_SOURCES = ("feedback", "finish")


# 人が中身（ページ・場所・頼み方）を書き直せる状態（直し中は直すループが読んでいる）
EDITABLE: set[str] = {"candidate", "accepted", "needs_human", "declined"}


class HistoryEntry(BaseModel):
    time: str
    event: str  # 足した・採用・見送り・書き直し・直した など
    note: str = ""


class RevisionItem(BaseModel):
    id: str
    source: Source
    status: Status
    pages: list[str] = Field(description="直すページの ID（ch05、appB、index など）")
    location: str = Field(default="", description="節の番号や、選んだ本文")
    problem: str = Field(description="何が問題か")
    request: str = Field(default="", description="どう直してほしいか")
    quoted: bool = Field(
        default=False,
        description="problem が読者の書いた文そのままか（エージェントには資料として渡す）",
    )
    created_at: str
    updated_at: str
    attempts: int = Field(default=0, description="直すループが終えた試行の数")
    judged: bool = Field(
        default=False, description="振り分け役が見たか（読者と仕上げから届いた候補だけが使う）"
    )
    ask: str = Field(
        default="",
        description="人に決めてほしいこと（振り分け役が書く。何を決めるか・案・おすすめ）",
    )
    history: list[HistoryEntry] = Field(default_factory=list)

    @property
    def status_label(self) -> str:
        return STATUS_LABELS[self.status]

    def to_json(self) -> dict:
        return {
            **self.model_dump(),
            "status_label": self.status_label,
            "source_label": SOURCE_LABELS[self.source],
            "editable": self.status in EDITABLE,
            "next_statuses": sorted(ALLOWED_BY_HUMAN[self.status]),
        }


class RevisionError(ValueError):
    """人の操作として受け付けられない（画面には理由を出す）。"""
