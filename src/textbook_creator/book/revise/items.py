"""修正項目（本のフォルダの revise/items.json）。

入口（画面で足す・チャット・読者のフィードバック・機械の検査）から届いた指摘を 1 か所に並べる。
読者のフィードバックと機械の検査の誤りは「候補」として届き、人が採用したものだけを直す。
画面で人が足したもの・チャットで人が確かめたものは、はじめから「採用」にする。

書き換えるのは画面のサーバーとループのコードだけ（エージェントには書かせない）。
人が変えられる状態の移り方は ALLOWED_BY_HUMAN に決め、それ以外（直し中・直した・要確認）は
直すループだけが付ける。
"""

from typing import Literal

from pydantic import BaseModel, Field

from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.workspace import BookPaths
from textbook_creator.engine.io import now_iso, read_json, write_json_atomic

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


class RevisionStore:
    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths

    def items(self) -> list[RevisionItem]:
        data = read_json(self.paths.revision_items_path) or {}
        return [RevisionItem.model_validate(item) for item in data.get("items", [])]

    def save(self, items: list[RevisionItem]) -> None:
        write_json_atomic(
            self.paths.revision_items_path, {"items": [item.model_dump() for item in items]}
        )

    def find(self, item_id: str) -> RevisionItem:
        for item in self.items():
            if item.id == item_id:
                return item
        raise KeyError(item_id)

    @staticmethod
    def next_id(items: list[RevisionItem]) -> str:
        numbers = [int(item.id[1:]) for item in items if item.id[1:].isdigit()]
        return f"r{max(numbers, default=0) + 1:04d}"

    def add(
        self,
        source: Source,
        pages: list[str],
        problem: str,
        request: str = "",
        location: str = "",
        quoted: bool = False,
    ) -> RevisionItem:
        pages = [page.strip() for page in pages if page.strip()]
        if not pages:
            raise RevisionError("直すページを 1 つ以上選んでください")
        if not problem.strip():
            raise RevisionError("何が問題かを書いてください")
        items = self.items()
        now = now_iso()
        # 人が足したもの・機械で確かめられる誤りは、はじめから採用。
        # 人の判断が要るもの（読者の文・仕上げの食い違い）は候補
        status: Status = "accepted" if source in ("human", "chat", "check") else "candidate"
        item = RevisionItem(
            id=self.next_id(items),
            source=source,
            status=status,
            pages=pages,
            location=location.strip(),
            problem=problem.strip(),
            request=request.strip(),
            quoted=quoted,
            created_at=now,
            updated_at=now,
            history=[HistoryEntry(time=now, event=f"{SOURCE_LABELS[source]}が足した")],
        )
        self.save([*items, item])
        return item

    def set_status(self, item_id: str, status: str, note: str = "") -> RevisionItem:
        """人の操作で状態を変える（採用・見送り・候補に戻す・やり直す）。"""
        items = self.items()
        item = self._pick(items, item_id)
        if status not in ALLOWED_BY_HUMAN.get(item.status, set()):
            raise RevisionError(
                f"{item.status_label}の項目は「{STATUS_LABELS.get(status, status)}」にできません"
            )
        item.status = status  # type: ignore[assignment]
        self._touch(item, STATUS_LABELS[status], note)
        self.save(items)
        return item

    def edit(
        self,
        item_id: str,
        pages: list[str] | None = None,
        location: str | None = None,
        request: str | None = None,
    ) -> RevisionItem:
        """中身を書き直す。読者の書いた問題（problem）は書き換えず、頼み方（request）で直す。"""
        items = self.items()
        item = self._pick(items, item_id)
        if item.status not in EDITABLE:
            raise RevisionError(f"{item.status_label}の項目は書き直せません")
        if pages is not None:
            pages = [page.strip() for page in pages if page.strip()]
            if not pages:
                raise RevisionError("直すページを 1 つ以上選んでください")
            item.pages = pages
        if location is not None:
            item.location = location.strip()
        if request is not None:
            item.request = request.strip()
        self._touch(item, "書き直し")
        self.save(items)
        return item

    # ---- 直すループだけが使う ----

    def next_accepted(self) -> RevisionItem | None:
        """次に直す項目（採用した項目のうち、いちばん古いもの）。"""
        accepted = [item for item in self.items() if item.status == "accepted"]
        return min(accepted, key=lambda item: item.id) if accepted else None

    def release_stale_fixing(self) -> list[str]:
        """前の実行が途中で終わり「直し中」のまま残った項目を、採用に戻す。"""
        items = self.items()
        released = []
        for item in items:
            if item.status == "fixing":
                item.status = "accepted"
                self._touch(item, "採用", "前の実行が途中で終わったので、もう一度直す")
                released.append(item.id)
        if released:
            self.save(items)
        return released

    def start_fixing(self, item_id: str) -> RevisionItem:
        items = self.items()
        item = self._pick(items, item_id)
        item.status = "fixing"
        self._touch(item, "直し中", f"{item.attempts + 1} 回目の試行")
        self.save(items)
        return item

    def finish(self, item_id: str, fixed: bool, note: str, max_attempts: int) -> RevisionItem:
        """試行の結果を付ける。直らず上限に達したら要確認、まだなら採用に戻して次の試行を待つ。"""
        items = self.items()
        item = self._pick(items, item_id)
        item.attempts += 1
        if fixed:
            item.status = "fixed"
        elif item.attempts >= max_attempts:
            item.status = "needs_human"
        else:
            item.status = "accepted"
        self._touch(item, STATUS_LABELS[item.status], note)
        self.save(items)
        return item

    def counts(self) -> dict[str, int]:
        counts = dict.fromkeys(STATUS_LABELS, 0)
        for item in self.items():
            counts[item.status] += 1
        return counts

    @staticmethod
    def _pick(items: list[RevisionItem], item_id: str) -> RevisionItem:
        for item in items:
            if item.id == item_id:
                return item
        raise KeyError(item_id)

    @staticmethod
    def _touch(item: RevisionItem, event: str, note: str = "") -> None:
        item.updated_at = now_iso()
        item.history.append(HistoryEntry(time=item.updated_at, event=event, note=note.strip()))


def revision_summary(paths: BookPaths) -> dict | None:
    """画面に出す、修正項目の数（項目がまだなければ None）。"""
    if not paths.revision_items_path.exists():
        return None
    return {"counts": RevisionStore(paths).counts()}


def revision_pages(paths: BookPaths) -> list[dict[str, str]]:
    """修正項目で選べるページ（章・付録・表紙）。設計書がなければ空。"""
    design = PlanStore(paths).latest_design()
    if design is None:
        return []
    outline = design["outline"]
    pages = [{"id": "index", "label": "表紙"}]
    for part in outline.get("parts", []):
        for chapter in part.get("chapters", []):
            number = int(chapter["id"].removeprefix("ch"))
            pages.append({"id": chapter["id"], "label": f"第 {number} 章　{chapter['title']}"})
    for appendix in outline.get("appendices", []):
        letter = appendix["id"].removeprefix("app")
        pages.append({"id": appendix["id"], "label": f"付録 {letter}　{appendix['title']}"})
    return pages
