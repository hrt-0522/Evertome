"""約束 4：成果物を読む口（本のバージョンを指定して、章を読む）。

生成が持つ本の中身を、ほかの基盤（評価など）が本のフォルダを知らずに読むための約束
（docs/design/evaluation.md「約束 4」、docs/design/data.md）。

- 読むときは必ず本のバージョン（本ごとの git の記録の commit）を指定する。
  作業中のファイルは読まない。
  同じバージョンを指定すれば、いつ読んでも同じものが返る（あとで本が書き換わっても採点がぶれない）
- 章の並びと題は、そのバージョンで確定していた最新の設計書から。本文は、そのバージョンの原稿
- 進み具合（関門を通った章・脇に置いた章・まだの章、仕上げが済んだか）も、そのバージョンの記録から
  （公開の前に見せる条件。#321）
- 出典・決めごとの台帳・見に行ったリンクは、使う採点ができたときに足す
  （足すときはバージョンを上げる）

HTTP の API（GET /api/v1/books/{id}/versions/{version}/chapters …）も同じ形で返す。
"""

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

ARTIFACTS_SCHEMA_VERSION = "1"

# 本のバージョン（git の SHA-1 か SHA-256 の 16 進。domain/versioning.py の COMMIT_PATTERN と同じ。
# 約束は生成を import しないので写す。同じことはテストが確かめる）
BOOK_VERSION_PATTERN = r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$"


class ArtifactNotFoundError(LookupError):
    """本・本のバージョン・章のどれかがない（API では 404）。"""


class ContractModel(BaseModel):
    """約束の型の土台。書き換えず、知らない項目は受け付けない。"""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ChapterSummary(ContractModel):
    """本のバージョンに並ぶ章 1 つ。"""

    id: str = Field(min_length=1, description="章の ID（ch01 など）")
    number: int = Field(ge=1, description="表示する番号（設計書の並び順の通し番号）")
    title: str = Field(description="章の題")
    written: bool = Field(description="このバージョンに原稿があるか")


class BookVersionChapters(ContractModel):
    """本の 1 つのバージョンの章の並び。"""

    schema_version: str = Field(default=ARTIFACTS_SCHEMA_VERSION, description="約束 4 のバージョン")
    book_id: str = Field(min_length=1)
    book_version: str = Field(pattern=BOOK_VERSION_PATTERN, description="本のバージョン")
    design_version: int | None = Field(
        description="章の並びを取った設計書のバージョン。設計書がまだなければ空"
    )
    chapters: tuple[ChapterSummary, ...]


class ChapterText(ContractModel):
    """本の 1 つのバージョンの、章 1 つの本文。"""

    schema_version: str = Field(default=ARTIFACTS_SCHEMA_VERSION, description="約束 4 のバージョン")
    book_id: str = Field(min_length=1)
    book_version: str = Field(pattern=BOOK_VERSION_PATTERN, description="本のバージョン")
    chapter_id: str = Field(min_length=1)
    number: int = Field(ge=1)
    title: str
    html: str = Field(description="章の原稿（HTML の断片。manuscript/<章>/draft.html）")


class BookVersionProgress(ContractModel):
    """本の 1 つのバージョンの進み具合（関門の判定の結果と仕上げ。#321）。

    章の ID は設計書の並び順。進み具合の記録がまだないバージョンでは recorded が偽で、並びは空。
    """

    schema_version: str = Field(default=ARTIFACTS_SCHEMA_VERSION, description="約束 4 のバージョン")
    book_id: str = Field(min_length=1)
    book_version: str = Field(pattern=BOOK_VERSION_PATTERN, description="本のバージョン")
    recorded: bool = Field(description="このバージョンに進み具合の記録があるか")
    passed: tuple[str, ...] = Field(description="関門を通った章")
    set_aside: tuple[str, ...] = Field(
        description="試行の上限まで通らず、脇に置いた章（人の確認が要る）"
    )
    unwritten: tuple[str, ...] = Field(description="まだ書いていない章（素材待ちを含む）")
    finished: bool = Field(description="仕上げが済んでいるか")


@runtime_checkable
class ArtifactReader(Protocol):
    """成果物を読む口。ないものは ArtifactNotFoundError。"""

    def chapters(self, book_id: str, book_version: str) -> BookVersionChapters: ...

    def chapter(self, book_id: str, book_version: str, chapter_id: str) -> ChapterText: ...

    def progress(self, book_id: str, book_version: str) -> BookVersionProgress: ...
