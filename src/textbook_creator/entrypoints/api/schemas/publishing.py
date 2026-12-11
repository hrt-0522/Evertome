"""公開の設定と、テスト公開・公開の型（#148）。"""

from pydantic import Field

from textbook_creator.delivery.domain.publishing import PublishTarget
from textbook_creator.entrypoints.api.schemas.common import ApiModel


class PublishSettings(ApiModel):
    """公開の設定（全部の本で共通）。"""

    repo_url: str = Field(description="公開用リポジトリの URL（空なら公開できない）")
    site_url: str = Field(description="Cloudflare Pages のサイトの本番の URL（空でもよい）")
    etag: str = Field(description="今の設定の印。PUT の If-Match に付ける")


class PublishSettingsUpdate(ApiModel):
    """公開の設定を丸ごと置き換える。"""

    repo_url: str = Field(max_length=2048, description="公開用リポジトリの URL")
    site_url: str = Field(default="", max_length=2048, description="サイトの本番の URL")


class PublishRequest(ApiModel):
    target: PublishTarget = Field(
        description="preview はテスト公開（preview ブランチ）、production は公開（main ブランチ）"
    )


class PublishResult(ApiModel):
    target: PublishTarget
    target_label: str = Field(description="画面に出す名前（テスト公開・公開）")
    branch: str = Field(description="置いた公開用リポジトリのブランチ")
    changed: bool = Field(description="false なら、前と同じ中身で何もしていない")
    commit: str | None = Field(description="ブランチの先頭の commit")
    url: str | None = Field(description="公開した本の URL（サイトの URL がなければ null）")
