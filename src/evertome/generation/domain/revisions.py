"""修正項目（本のフォルダの revise/items.json）。

入口（画面で足す・チャット・読者のフィードバック・仕上げ・機械の検査）から届いた指摘を
1 か所に並べる。
画面で人が足したもの・チャットで人が確かめたもの・機械の検査の誤りは、はじめから「採用」にする。
読者のフィードバックと仕上げの指摘は「候補」として届き、直すループの振り分け役が 1 件ずつ見て、
決められるものは採用（頼み方を具体的に書き直す）か見送りにし、人が決めるものだけを候補に残す
（docs/design/phases/revision.md）。

書き換えるのは画面のサーバーとループのコードだけ（エージェントには書かせない）。
人が変えられる状態の移り方は ALLOWED_BY_HUMAN に決め、それ以外（直し中・直した・要確認）は
直すループだけが付ける。

ここには項目の形と状態の決まりだけを置く。読み書きは adapters/storage/revisions.py。
"""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from evertome.generation.domain.layout import COVER_ID

Source = Literal["human", "chat", "feedback", "check", "finish"]


Status = Literal["candidate", "accepted", "fixing", "fixed", "needs_human", "declined"]
# 項目の種類。fix：直す役が指摘のところを直す。rewrite：章を 1 つ、執筆役が書き直す
# （実行フェーズと同じ章の試行を、修正のフェーズの中で動かす。#41）。表紙の本文も選べる（#80）
Kind = Literal["fix", "rewrite"]
KIND_LABELS: dict[str, str] = {"fix": "直す", "rewrite": "章を書き直す"}
REWRITE_PAGES = "章を書き直す項目は、章を 1 つだけ選んでください（表紙の本文も選べます）"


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
# 振り分け役の判断。著者に聞く判断（ask）は 2026-11-18 になくした（#52）
JUDGE_DECISIONS = ("fix", "duplicate", "not_a_problem")


# 人が中身（ページ・場所・頼み方）を書き直せる状態（直し中は直すループが読んでいる）
EDITABLE: set[str] = {"candidate", "accepted", "needs_human", "declined"}


class HistoryEntry(BaseModel):
    """履歴 1 つ。event・note は日本語の文。画面が言い直せるよう、code と値も残す（#466）。

    code のない前の記録は、event の文から読み替える（読み替えられなければ None で、文のまま出す）。
    note の code は、決まった文のメモにだけ付ける（人や役が書いたメモは中身のまま）。
    """

    time: str
    event: str  # 足した・採用・見送り・書き直し・直した など
    note: str = ""
    event_code: str | None = None
    event_values: dict[str, str] = {}
    note_code: str | None = None
    note_values: dict[str, str] = {}

    @model_validator(mode="after")
    def read_old_event(self) -> "HistoryEntry":
        if self.event_code is None:
            self.event_code, self.event_values = event_code_of(self.event)
        return self


class RevisionItem(BaseModel):
    id: str
    source: Source
    status: Status
    kind: Kind = Field(default="fix", description="fix：直す。rewrite：章を書き直す")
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
    attempts: int = Field(
        default=0, description="直すループが終えた試行の数（人が要確認から採用に戻すと数え直す）"
    )
    rewrite_base_attempt: int | None = Field(
        default=None,
        description=(
            "章を書き直す項目で、最初に書き直した章の試行の番号。その試行の 1 周目の前の写しが、"
            "書き直す前の章。合格するか要確認になるまで、次の試行は前の試行の原稿から続ける"
        ),
    )
    judged: bool = Field(
        default=False, description="振り分け役が見たか（読者と仕上げから届いた候補だけが使う）"
    )
    ask: str = Field(
        default="",
        description=(
            "人に決めてほしいこと（2026-11-18 より前の振り分け役が書いた。"
            "今は書かない。次の振り分けで決め直すと消える）"
        ),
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


# ---- 修正項目の操作の規則 ----
# 読み書きは application/records.py の Revisions が、保存の約束を通して行う


def pick_item(items: list[RevisionItem], item_id: str) -> RevisionItem:
    for item in items:
        if item.id == item_id:
            return item
    raise KeyError(item_id)


def event_code_of(event: str) -> tuple[str | None, dict[str, str]]:
    """履歴の出来事の文から code と値を読む（足した・状態の名前・書き直し）。"""
    for source, label in SOURCE_LABELS.items():
        if event == f"{label}が足した":
            return "added", {"source": source}
    for status, label in STATUS_LABELS.items():
        if event == label:
            return status, {}
    if event == "書き直し":
        return "rewrite", {}
    return None, {}


def touch(
    item: RevisionItem,
    event: str,
    note: str = "",
    *,
    now: str,
    note_code: str | None = None,
    note_values: dict[str, str] | None = None,
) -> None:
    """更新した時刻と、履歴の 1 行を足す。時刻は呼ぶ側が渡す（domain は時計を読まない。#240）。"""
    item.updated_at = now
    item.history.append(
        HistoryEntry(
            time=item.updated_at,
            event=event,
            note=note.strip(),
            note_code=note_code,
            note_values=note_values or {},
        )
    )


def is_chapter(page: str) -> bool:
    """章のページか（ch01 など。付録・表紙は章ではない）。"""
    return page.startswith("ch") and page[2:].isdigit()


def can_rewrite(page: str) -> bool:
    """執筆役が書き直せるページか（章と表紙の本文。付録は書き直せない。#80）。"""
    return is_chapter(page) or page == COVER_ID


def next_id(items: list[RevisionItem]) -> str:
    numbers = [int(item.id[1:]) for item in items if item.id[1:].isdigit()]
    return f"r{max(numbers, default=0) + 1:04d}"


def new_item(
    items: list[RevisionItem],
    source: Source,
    pages: list[str],
    problem: str,
    request: str = "",
    location: str = "",
    quoted: bool = False,
    kind: Kind = "fix",
    *,
    now: str,
) -> RevisionItem:
    """新しい項目（items にはまだ足さない）。"""
    pages = [page.strip() for page in pages if page.strip()]
    if not pages:
        raise RevisionError("直すページを 1 つ以上選んでください")
    if kind == "rewrite" and (len(pages) != 1 or not can_rewrite(pages[0])):
        raise RevisionError(REWRITE_PAGES)
    if not problem.strip():
        raise RevisionError("何が問題かを書いてください")
    # 人が足したもの・機械で確かめられる誤りは、はじめから採用。
    # 人の判断が要るもの（読者の文・仕上げの食い違い）は候補
    status: Status = "accepted" if source in ("human", "chat", "check") else "candidate"
    return RevisionItem(
        id=next_id(items),
        source=source,
        status=status,
        kind=kind,
        pages=pages,
        location=location.strip(),
        problem=problem.strip(),
        request=request.strip(),
        quoted=quoted,
        created_at=now,
        updated_at=now,
        history=[HistoryEntry(time=now, event=f"{SOURCE_LABELS[source]}が足した")],
    )


def set_status_by_human(
    item: RevisionItem, status: str, note: str = "", *, now: str
) -> RevisionItem:
    """人の操作で状態を変える（採用・見送り・候補に戻す・やり直す）。"""
    if status not in ALLOWED_BY_HUMAN.get(item.status, set()):
        raise RevisionError(
            f"{item.status_label}の項目は「{STATUS_LABELS.get(status, status)}」にできません"
        )
    if item.status == "needs_human" and status == "accepted":
        item.attempts = 0  # 人がもう一度直すと決めた：試行の上限を数え直す（履歴は残る）
    item.status = status  # type: ignore[assignment]
    touch(item, STATUS_LABELS[status], note, now=now)
    return item


def edit_item(
    item: RevisionItem,
    pages: list[str] | None = None,
    location: str | None = None,
    request: str | None = None,
    *,
    now: str,
) -> RevisionItem:
    """中身を書き直す。読者の書いた問題（problem）は書き換えず、頼み方（request）で直す。"""
    if item.status not in EDITABLE:
        raise RevisionError(f"{item.status_label}の項目は書き直せません")
    if pages is not None:
        pages = [page.strip() for page in pages if page.strip()]
        if not pages:
            raise RevisionError("直すページを 1 つ以上選んでください")
        if item.kind == "rewrite" and (len(pages) != 1 or not can_rewrite(pages[0])):
            raise RevisionError(REWRITE_PAGES)
        item.pages = pages
    if location is not None:
        item.location = location.strip()
    if request is not None:
        item.request = request.strip()
    touch(item, "書き直し", now=now)
    return item


def unjudged(items: list[RevisionItem]) -> list[RevisionItem]:
    """振り分け役がまだ見ていない候補（読者と仕上げから届いたもの）。古い順。

    2026-11-18 より前に「著者に聞く」で残った候補（ask が付いたもの）も、決め直すために含める。
    """
    return [
        item
        for item in items
        if item.status == "candidate"
        and item.source in JUDGED_SOURCES
        and (not item.judged or item.ask)
    ]


def apply_judgment(
    item: RevisionItem, decision: str, request: str, reason: str, *, now: str
) -> RevisionItem:
    """振り分け役の判断を付ける（候補の項目だけに使う）。

    fix は採用、duplicate・not_a_problem は見送り。人に聞く判断はない（#52）。
    """
    if decision not in JUDGE_DECISIONS:
        raise RevisionError(f"振り分けの判断は {'・'.join(JUDGE_DECISIONS)} のどれかです")
    item.judged = True
    item.ask = ""
    if decision == "fix":
        item.status = "accepted"
        if request.strip():
            item.request = request.strip()
        touch(
            item,
            "採用",
            f"振り分け役が決めた：{reason}",
            now=now,
            note_code="judged_accepted",
            note_values={"reason": reason},
        )
    else:
        item.status = "declined"
        touch(
            item,
            "見送り",
            f"振り分け役：{reason}",
            now=now,
            note_code="judged_declined",
            note_values={"reason": reason},
        )
    return item


def decline_stale_checks(
    items: list[RevisionItem], current: set[tuple[tuple[str, ...], str]], *, now: str
) -> list[str]:
    """機械の検査でもう出てこない誤りの項目（まだ直していないもの）を見送りにする。"""
    declined = []
    for item in items:
        if (
            item.source == "check"
            and item.status in ("candidate", "accepted")
            and (tuple(item.pages), item.problem) not in current
        ):
            item.status = "declined"
            touch(
                item,
                "見送り",
                "機械の検査でもう出てこない（直ったか、決めごとが変わった）",
                now=now,
                note_code="check_gone",
            )
            declined.append(item.id)
    return declined


def next_accepted(items: list[RevisionItem]) -> RevisionItem | None:
    """次に直す項目（採用した項目のうち、いちばん古いもの）。"""
    accepted = [item for item in items if item.status == "accepted"]
    return min(accepted, key=lambda item: item.id) if accepted else None


def release_stale_fixing(items: list[RevisionItem], *, now: str) -> list[str]:
    """前の実行が途中で終わり「直し中」のまま残った項目を、採用に戻す。"""
    released = []
    for item in items:
        if item.status == "fixing":
            item.status = "accepted"
            touch(
                item,
                "採用",
                "前の実行が途中で終わったので、もう一度直す",
                now=now,
                note_code="interrupted",
            )
            released.append(item.id)
    return released


# 直すページの章が要確認なので、直さずに待たせた項目に付けるメモ
HELD_NOTE = "設計・組立の未解決または原稿変更のため保留"
# 直すうちに設計・組立の問題が見つかり、章を戻した項目に付けるメモ（章をまたぐ項目だけ。#783）
RETURNED_NOTE = "設計・組立から直すため、章が直ったらもう一度確かめる"


def is_held(item: RevisionItem) -> bool:
    """章が直るのを待っているか。直れば自分で採用に戻すので、人の番ではない。"""
    return (
        item.status == "needs_human"
        and bool(item.history)
        and item.history[-1].note in (HELD_NOTE, RETURNED_NOTE)
    )


def wait_for_chapters(item: RevisionItem, *, now: str) -> bool:
    """章を設計・組立に戻した項目を、章が直るまで待たせる。同じ理由で回り続けないよう 1 回だけ。"""
    if item.status != "needs_human" or any(e.note == RETURNED_NOTE for e in item.history):
        return False
    touch(item, STATUS_LABELS[item.status], RETURNED_NOTE, now=now)
    return True


def release_held(items: list[RevisionItem], blocked: set[str], *, now: str) -> list[str]:
    """章を待たせていた項目のうち、待つ章がなくなったものを採用に戻す。"""
    released = []
    for item in items:
        if is_held(item) and not blocked.intersection(item.pages):
            item.status = "accepted"
            item.attempts = 0
            touch(item, "採用", "待っていた章が直ったので、もう一度直す", now=now)
            released.append(item.id)
    return released


def start_fixing(
    item: RevisionItem, rewrite_attempt: int | None = None, *, now: str
) -> RevisionItem:
    """直し始める。章を書き直す項目は、その章の試行の番号を渡す（最初の 1 回だけ覚える）。"""
    item.status = "fixing"
    if rewrite_attempt is not None and item.rewrite_base_attempt is None:
        item.rewrite_base_attempt = rewrite_attempt
    number = str(item.attempts + 1)
    touch(
        item,
        "直し中",
        f"{number} 回目の試行",
        now=now,
        note_code="attempt",
        note_values={"number": number},
    )
    return item


def finish_attempt(
    item: RevisionItem, fixed: bool, note: str, max_attempts: int, *, now: str
) -> RevisionItem:
    """試行の結果を付ける。直らず上限に達したら要確認、まだなら採用に戻して次の試行を待つ。"""
    item.attempts += 1
    if fixed:
        item.status = "fixed"
    elif item.attempts >= max_attempts:
        item.status = "needs_human"
    else:
        item.status = "accepted"
    if item.status != "accepted":
        item.rewrite_base_attempt = None  # 書き直しの続きは、ここで終わり
    touch(item, STATUS_LABELS[item.status], note, now=now)
    return item


def count_items(items: list[RevisionItem]) -> dict[str, int]:
    counts = dict.fromkeys(STATUS_LABELS, 0)
    for item in items:
        counts[item.status] += 1
    return counts
