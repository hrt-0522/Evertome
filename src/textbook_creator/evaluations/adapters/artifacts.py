"""採点するものを読む口を、約束 4（成果物を読む口）でつなぐ（#341）。

評価の基盤は本のフォルダも生成のコードも知らず、約束 4 の ArtifactReader だけを通して読む。
同じ本のバージョンを読めば、いつ読んでも同じ章が返るので、採点はあとからでもぶれない。
"""

from textbook_creator.contracts.artifacts import ArtifactReader
from textbook_creator.evaluations.domain.ports import ChapterToGrade


class ArtifactChapterReader:
    """評価の ChapterReader。原稿のある章だけを、設計書の並び順で返す。"""

    def __init__(self, artifacts: ArtifactReader) -> None:
        self.artifacts = artifacts

    def chapter_ids(self, book_id: str, book_version: str) -> list[str]:
        listing = self.artifacts.chapters(book_id, book_version)
        return [chapter.id for chapter in listing.chapters if chapter.written]

    def read_chapter(self, book_id: str, book_version: str, chapter_id: str) -> ChapterToGrade:
        chapter = self.artifacts.chapter(book_id, book_version, chapter_id)
        return ChapterToGrade(
            book_id=chapter.book_id,
            book_version=chapter.book_version,
            chapter_id=chapter.chapter_id,
            title=chapter.title,
            html=chapter.html,
        )
