"""本のバージョンの記録と、その控え（本ごとの非公開の GitHub リポジトリ）の型（#148）。"""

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
