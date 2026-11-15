"""本 1 冊（一覧に出す名前と置き場所）と、章の進み具合（実行フェーズの progress.json の中身）と、
その状態の規則。"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from textbook_creator.domain.layout import BookPaths


@dataclass(frozen=True)
class Book:
    """本 1 冊。books/ の下の、book.json があるフォルダ 1 つ。"""

    id: str  # フォルダの名前
    name: str  # 画面に出す名前（要件書の題が決まれば、その題）
    root: Path
    simulate: bool  # 作り物のセッションで動かす（利用枠を使わずに画面と流れを試す）
    created_at: str

    @property
    def paths(self) -> BookPaths:
        return BookPaths(self.root)

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "root": str(self.root),
            "simulate": self.simulate,
            "created_at": self.created_at,
        }


ChapterStatus = Literal["todo", "passed", "needs_human"]


STATUS_LABELS = {"todo": "これから", "passed": "合格", "needs_human": "要確認"}


class ChapterProgress(BaseModel):
    id: str
    title: str
    part_id: str
    plan_digest: str  # 設計書の章の中身の印。変わったら書き直す
    status: ChapterStatus = "todo"
    attempts: int = 0  # 終えた試行の数
    note: str = ""  # 最後の結果
    waiting_for: list[str] = []  # まだ置かれていない素材の ID。あるあいだは書かずに後回しにする

    @property
    def status_label(self) -> str:
        if self.status == "todo" and self.waiting_for:
            return "素材待ち"
        return STATUS_LABELS[self.status]


class Progress(BaseModel):
    design_version: str
    chapters: list[ChapterProgress]

    def find(self, chapter_id: str) -> ChapterProgress:
        for chapter in self.chapters:
            if chapter.id == chapter_id:
                return chapter
        raise KeyError(f"進み具合に {chapter_id} がありません")

    def next_todo(self) -> ChapterProgress | None:
        """次に書く章。素材待ちの章は飛ばす。"""
        return next(
            (
                chapter
                for chapter in self.chapters
                if chapter.status == "todo" and not chapter.waiting_for
            ),
            None,
        )

    def counts(self) -> dict[str, int]:
        counts = dict.fromkeys(STATUS_LABELS, 0)
        for chapter in self.chapters:
            counts[chapter.status] += 1
        return counts

    def waiting_count(self) -> int:
        """素材待ちの章の数（これからの章に含まれる）。"""
        return sum(
            1 for chapter in self.chapters if chapter.status == "todo" and chapter.waiting_for
        )


def reopen_chapters(progress: Progress, chapter_ids: list[str], reason: str) -> None:
    """章を実行の「これから」に戻す（仕上げで人が選んだとき）。理由は執筆役に渡す。"""
    known = {chapter.id for chapter in progress.chapters}
    unknown = [chapter_id for chapter_id in chapter_ids if chapter_id not in known]
    if unknown or not chapter_ids:
        raise ValueError("戻す章がない・知らない章：" + "、".join(unknown))
    if not reason.strip():
        raise ValueError("戻す理由を書いてください（執筆役に渡します）")
    for chapter in progress.chapters:
        if chapter.id in chapter_ids:
            chapter.status = "todo"
            chapter.attempts = 0
            chapter.note = f"仕上げで実行に戻した：{reason.strip()}"
