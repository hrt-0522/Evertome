"""本のサイトの公開（#74）の規則：公開の先（テスト公開と公開）、設定、URL（配布の基盤。docs/design/delivery.md）。

公開用の名前の規則は、本の設定なので生成（domain/publishing.py）が持つ。

公開は「Reading Room（GitHub の reading-room）の望む状態を書き換え、Cloudflare Pages がそれを見て
組み立てる」形（ADR 0106）。
- テスト公開は preview ブランチ、公開は main ブランチを Pages が組み立てる
- サイトの中では、本ごとに <公開用の名前>/ のフォルダに置く。トップは Reading Room の本の一覧
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from urllib.parse import urlsplit, urlunsplit


class PublishTarget(StrEnum):
    PREVIEW = "preview"  # テスト公開
    PRODUCTION = "production"  # 公開


# 公開の先ごとの、Reading Room のブランチ（Pages が組み立てるブランチ）
BRANCHES: dict[PublishTarget, str] = {
    PublishTarget.PREVIEW: "preview",
    PublishTarget.PRODUCTION: "main",
}

TARGET_LABELS: dict[PublishTarget, str] = {
    PublishTarget.PREVIEW: "テスト公開",
    PublishTarget.PRODUCTION: "公開",
}


class PublishError(Exception):
    """公開の前に分かる配布の側の問題（公開用リポジトリの設定がない）。何も変えていない。"""


class UnknownReleaseError(PublishError):
    """成果物の置き場に、そのリリースがない。"""


class PublishFailedError(Exception):
    """公開の途中で失敗した（GitHub の API が断ったなど）。メッセージに何が断られたかを含む。"""


@dataclass(frozen=True)
class PublishSettings:
    """3 冊で共通の設定。repo_url は公開用リポジトリ、site_url は Cloudflare Pages の本番の URL。"""

    repo_url: str = ""
    site_url: str = ""

    def to_json(self) -> dict[str, Any]:
        return {"repo_url": self.repo_url, "site_url": self.site_url}


@dataclass(frozen=True)
class PublishMetadata:
    """公開する本の紹介に使う、確定済みの要件書の項目。"""

    description: str = ""
    audience: str = ""
    goals: tuple[str, ...] = ()

    @classmethod
    def from_fields(cls, fields: dict[str, Any]) -> "PublishMetadata":
        description = fields.get("description", fields.get("theme"))
        audience = fields.get("audience")
        goals = fields.get("goals")
        return cls(
            description=description.strip() if isinstance(description, str) else "",
            audience=audience.strip() if isinstance(audience, str) else "",
            goals=tuple(goal.strip() for goal in goals if isinstance(goal, str) and goal.strip())
            if isinstance(goals, (list, tuple))
            else (),
        )


@dataclass(frozen=True)
class PublishCommit:
    """公開用リポジトリに置いた結果。changed が False なら、前と同じ中身で commit していない。"""

    changed: bool
    commit: str | None  # Reading Room の main の commit（望む状態を書いたもの）


@dataclass(frozen=True)
class PublishResult:
    target: PublishTarget
    branch: str
    changed: bool
    commit: str | None
    url: str | None  # サイトの URL の設定がなければ None
    release_id: str = ""  # 出したリリース（約束 5。#319）
    book_version: str = ""  # リリースのもとにした本のバージョン
    action: str = "deploy"  # deploy・promote・rollback（delivery/domain/deployments.py）

    def to_json(self) -> dict[str, Any]:
        return {
            "target": self.target.value,
            "target_label": TARGET_LABELS[self.target],
            "branch": self.branch,
            "changed": self.changed,
            "commit": self.commit,
            "url": self.url,
            "release_id": self.release_id,
            "book_version": self.book_version,
            "action": self.action,
        }


def site_root_url(site_url: str, target: PublishTarget) -> str | None:
    """公開の先のサイトのトップの URL。

    テスト公開の URL は、Cloudflare Pages のブランチの別名（preview.<プロジェクト>.pages.dev）。
    pages.dev 以外の名前（自分のドメイン）のときは、テスト公開の URL を決められないので None。
    """
    site_url = site_url.strip()
    if not site_url:
        return None
    parts = urlsplit(site_url if "://" in site_url else f"https://{site_url}")
    host = parts.hostname or ""
    if target is PublishTarget.PREVIEW:
        if not host.endswith(".pages.dev"):
            return None
        host = f"{BRANCHES[PublishTarget.PREVIEW]}.{host}"
    return urlunsplit((parts.scheme or "https", host, "/", "", ""))


def book_url(site_url: str, target: PublishTarget, slug: str) -> str | None:
    root = site_root_url(site_url, target)
    return None if root is None else f"{root}{slug}/"
