"""章の進み具合（実行フェーズの progress.json の中身）と、その状態の規則。"""

from typing import Literal

from pydantic import BaseModel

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
