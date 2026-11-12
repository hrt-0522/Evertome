"""修正項目の読み書き（revise/items.json）。項目の形と状態の決まりは domain/revisions.py。"""

from textbook_creator.common.files import now_iso, read_json, write_json_atomic
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.revisions import (
    ALLOWED_BY_HUMAN,
    EDITABLE,
    JUDGED_SOURCES,
    SOURCE_LABELS,
    STATUS_LABELS,
    HistoryEntry,
    RevisionError,
    RevisionItem,
    Source,
    Status,
)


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

    def unjudged(self) -> list[RevisionItem]:
        """振り分け役がまだ見ていない候補（読者と仕上げから届いたもの）。古い順。"""
        return [
            item
            for item in self.items()
            if item.status == "candidate" and item.source in JUDGED_SOURCES and not item.judged
        ]

    def apply_judgment(
        self, item_id: str, decision: str, request: str, ask: str, reason: str
    ) -> RevisionItem:
        """振り分け役の判断を付ける。

        fix は採用、duplicate・not_a_problem は見送り、ask は候補のまま（人に聞くことを残す）。
        """
        items = self.items()
        item = self._pick(items, item_id)
        if item.status != "candidate":
            return item  # 振り分けている間に、人が先に決めた
        item.judged = True
        if decision == "fix":
            item.status = "accepted"
            if request.strip():
                item.request = request.strip()
            self._touch(item, "採用", f"振り分け役が決めた：{reason}")
        elif decision in ("duplicate", "not_a_problem"):
            item.status = "declined"
            self._touch(item, "見送り", f"振り分け役：{reason}")
        else:
            item.ask = ask.strip()
            self._touch(item, "あなたに確認", f"振り分け役：{reason}")
        self.save(items)
        return item

    def decline_stale_checks(self, current: set[tuple[tuple[str, ...], str]]) -> list[str]:
        """機械の検査でもう出てこない誤りの項目（まだ直していないもの）を見送りにする。"""
        items = self.items()
        declined = []
        for item in items:
            if (
                item.source == "check"
                and item.status in ("candidate", "accepted")
                and (tuple(item.pages), item.problem) not in current
            ):
                item.status = "declined"
                self._touch(
                    item, "見送り", "機械の検査でもう出てこない（直ったか、決めごとが変わった）"
                )
                declined.append(item.id)
        if declined:
            self.save(items)
        return declined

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
