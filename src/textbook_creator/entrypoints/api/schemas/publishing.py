"""公開の設定と、テスト公開・公開の型（#148）。"""

from pydantic import Field

from textbook_creator.delivery.domain.deployments import DeploymentAction, DeploymentStatus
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
        description=(
            "preview はテスト公開（本のバージョンからリリースを作り、preview ブランチに出す）、"
            "production は公開（テスト公開に出ているリリースを、作り直さずに main ブランチに"
            "上げる）"
        )
    )


class RollbackRequest(ApiModel):
    target: PublishTarget = Field(description="戻す公開の先")
    release_id: str = Field(
        pattern=r"^[0-9a-f]{64}$",
        description="戻す先のリリース（前にその公開の先に出したもの。GET /books/{id}/deployments）",
    )


class Deployment(ApiModel):
    """出した 1 回（配布の記録。書き換えない）。"""

    id: str
    environment: PublishTarget = Field(description="公開の先")
    slug: str = Field(description="公開用の名前")
    book_id: str
    release_id: str = Field(description="出したリリース")
    book_version: str = Field(description="リリースのもとにした本のバージョン")
    action: DeploymentAction
    started_at: str = Field(description="始めた時刻（ISO 8601）")
    finished_at: str = Field(description="終わった時刻（ISO 8601）")
    status: DeploymentStatus
    changed: bool = Field(description="false なら、前と同じ中身で公開用リポジトリは変わっていない")
    site_commit: str | None = Field(description="公開用リポジトリのブランチの先頭の commit")
    error: str = Field(description="失敗したときの理由（成功なら空）")


class EnvironmentState(ApiModel):
    """公開の先 1 つの今の中身と、戻せるリリース。"""

    target: PublishTarget
    current: Deployment | None = Field(description="今出ているもの（最後に成功した 1 回）")
    rollback_candidates: list[Deployment] = Field(
        description="前に出していて、置き場に残っているリリース（新しい順）"
    )


class Deployments(ApiModel):
    """本の配布の記録（#319）。"""

    environments: list[EnvironmentState]
    history: list[Deployment] = Field(description="新しい順の記録（20 件まで）")
