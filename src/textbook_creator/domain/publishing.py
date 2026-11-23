"""本のサイトの公開（#74）の規則：公開用の名前、公開の先（テスト公開と公開）、URL。

公開は「公開用の GitHub リポジトリに site/ を置き、Cloudflare Pages がそれを見て出す」形。
- テスト公開は preview ブランチ、公開は main ブランチに push する
- リポジトリの中では、本ごとに <公開用の名前>/ のフォルダに置く。トップは本の目次
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from urllib.parse import urlsplit, urlunsplit


class PublishTarget(StrEnum):
    PREVIEW = "preview"  # テスト公開
    PRODUCTION = "production"  # 公開


# 公開の先ごとの、公開用リポジトリのブランチ
BRANCHES: dict[PublishTarget, str] = {
    PublishTarget.PREVIEW: "preview",
    PublishTarget.PRODUCTION: "main",
}

TARGET_LABELS: dict[PublishTarget, str] = {
    PublishTarget.PREVIEW: "テスト公開",
    PublishTarget.PRODUCTION: "公開",
}

# URL のフォルダ名になる。英小文字・数字・ハイフン（端はハイフンにしない）、63 文字まで
SLUG_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
SLUG_RULE = (
    "公開用の名前は、英小文字・数字・ハイフンで 63 文字までにしてください（端はハイフンにしない）"
)


class PublishError(Exception):
    """公開の前に分かる問題（設定がない、名前がない、site/ がない）。何も変えていない。"""


class PublishFailedError(Exception):
    """公開の途中で失敗した（git の clone・fetch・push など）。メッセージに git の出力を含む。"""


def check_slug(slug: str) -> str:
    """公開用の名前を確かめ、前後の空白を除いたものを返す。規則に合わなければ ValueError。"""
    slug = slug.strip()
    if not SLUG_PATTERN.match(slug):
        raise ValueError(SLUG_RULE)
    return slug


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
    commit: str | None  # ブランチの先頭の commit（空のリポジトリで変更がなければ None）


@dataclass(frozen=True)
class PublishResult:
    target: PublishTarget
    branch: str
    changed: bool
    commit: str | None
    url: str | None  # サイトの URL の設定がなければ None

    def to_json(self) -> dict[str, Any]:
        return {
            "target": self.target.value,
            "target_label": TARGET_LABELS[self.target],
            "branch": self.branch,
            "changed": self.changed,
            "commit": self.commit,
            "url": self.url,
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
