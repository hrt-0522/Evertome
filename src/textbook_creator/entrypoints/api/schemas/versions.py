"""本のバージョンの記録と、その控え（本ごとの非公開の GitHub リポジトリ）の型（#148）。"""

from typing import Literal

from pydantic import Field

from textbook_creator.entrypoints.api.schemas.common import SPACES, ApiModel


class VersionEntry(ApiModel):
    """記録の 1 件（本のフォルダの git の 1 コミット）。"""

    commit: str = Field(description="記録の commit")
    short: str = Field(description="commit の頭 7 文字")
    recorded_at: str = Field(description="記録した時刻（ISO 8601）")
    message: str = Field(description="何の区切りで記録したか")
    files_changed: int = Field(description="変わったファイルの数")


class VersionPage(ApiModel):
    """記録の一覧の 1 ページ（新しい順）。"""

    items: list[VersionEntry]
    next_cursor: str | None = Field(description="続きがあれば、次に cursor に渡す値")


class BackupStatus(ApiModel):
    """控えの状態。remote_url が空なら控えを送らない（記録は手元にだけ残る）。"""

    remote_url: str = Field(description="控えを送る先")
    pushed_commit: str | None = Field(description="最後に送った記録の commit")
    last_push_at: str | None = Field(description="最後に送った時刻")
    last_error: str | None = Field(description="最後に送れなかった理由（送れたら空）")
    unpushed: int = Field(description="まだ送っていない記録の数")
    etag: str = Field(description="今の控えの先の印。PUT の If-Match に付ける")


# 控えの先の書き方（domain/versioning.py の check_remote_url と同じ決まり。空は「送らない」）
# 前後の空白は除いて使う
REMOTE_URL_PATTERN = rf"^[{SPACES}]*(?:(?:https://|git@|ssh://|file://)[^{SPACES}]+)?[{SPACES}]*$"


class BackupUpdate(ApiModel):
    remote_url: str = Field(
        pattern=REMOTE_URL_PATTERN,
        max_length=2048,
        description=(
            "控えを送る先（https://github.com/<持ち主>/<名前>.git など）。"
            "空にすると送るのをやめる（記録は残る）"
        ),
    )


# ---- 約束 4：本のバージョンを指定して成果物を読む（#341） ----
# 形は contracts/artifacts.py と同じ（tests/entrypoints/api/test_artifacts_api.py が確かめる）


class VersionChapter(ApiModel):
    """本のバージョンに並ぶ章 1 つ。"""

    id: str = Field(description="章の ID（ch01 など）")
    number: int = Field(ge=1, description="表示する番号（設計書の並び順の通し番号）")
    title: str = Field(description="章の題")
    written: bool = Field(description="このバージョンに原稿があるか")


class VersionChapters(ApiModel):
    """本の 1 つのバージョンの章の並び（そのバージョンで最新の設計書から）。"""

    schema_version: str = Field(description="約束 4 のバージョン")
    book_id: str
    book_version: str = Field(description="本のバージョン（記録の commit）")
    design_version: int | None = Field(
        description="章の並びを取った設計書のバージョン。設計書がまだなければ空"
    )
    chapters: list[VersionChapter]


class VersionChapterText(ApiModel):
    """本の 1 つのバージョンの、章 1 つの本文。"""

    schema_version: str = Field(description="約束 4 のバージョン")
    book_id: str
    book_version: str = Field(description="本のバージョン（記録の commit）")
    chapter_id: str
    number: int = Field(ge=1)
    title: str
    html: str = Field(description="章の原稿（HTML の断片）")


class VersionProgress(ApiModel):
    """本の 1 つのバージョンの進み具合（関門の判定の結果と仕上げ。#321）。"""

    schema_version: str = Field(description="約束 4 のバージョン")
    book_id: str
    book_version: str = Field(description="本のバージョン（記録の commit）")
    recorded: bool = Field(description="このバージョンに進み具合の記録があるか")
    passed: list[str] = Field(description="関門を通った章")
    set_aside: list[str] = Field(description="試行の上限まで通らず、脇に置いた章")
    unwritten: list[str] = Field(description="まだ書いていない章（素材待ちを含む）")
    finished: bool = Field(description="仕上げが済んでいるか")


# ---- 本の変更の記録（#239） ----

ChangeStatus = Literal["added", "changed", "removed"]
ChangeKind = Literal["same", "added", "removed", "skipped"]


class ChapterChange(ApiModel):
    """記録 1 件で本文が変わった章 1 つ。"""

    chapter_id: str
    number: int | None = Field(description="設計書の並び順の番号（設計書にない章は null）")
    title: str = Field(description="章の題（設計書にない章は空）")
    status: ChangeStatus = Field(
        description="足した（added）・直した（changed）・消した（removed）"
    )
    added: int = Field(ge=0, description="足したまとまり（段落・見出しなど）の数")
    removed: int = Field(ge=0, description="消したまとまりの数")


class VersionChanges(ApiModel):
    """記録 1 件で変わったもの（ひとつ前の記録と比べて）。"""

    book_id: str
    book_version: str = Field(description="本のバージョン（記録の commit）")
    parent: str | None = Field(description="比べた、ひとつ前の記録（初めの記録なら null）")
    chapters: list[ChapterChange] = Field(description="本文が変わった章（設計書の並び順）")
    other_files: int = Field(ge=0, description="章の原稿のほかに変わったファイルの数")


class DiffBlock(ApiModel):
    """差分のまとまり 1 つ。"""

    kind: ChangeKind = Field(
        description="変わっていない（same）・足した（added）・消した（removed）・省いた（skipped）"
    )
    text: str | None = Field(description="まとまりの字（省いたときは null）")
    count: int = Field(ge=1, description="まとまりの数（省いたときは省いた数、ほかは 1）")


class ChapterDiff(ApiModel):
    """記録 1 件での章 1 つの本文の差分。"""

    book_id: str
    book_version: str
    parent: str | None
    chapter_id: str
    number: int | None
    title: str
    added: int = Field(ge=0)
    removed: int = Field(ge=0)
    blocks: list[DiffBlock]
