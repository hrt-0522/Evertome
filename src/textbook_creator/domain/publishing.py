"""公開用の名前（URL のフォルダ名）の規則。本の設定なので生成が持つ。

公開の先・公開の設定・URL など、出すことの規則は配布の基盤（delivery/domain/publishing.py）にある。
"""

import re

# URL のフォルダ名になる。英小文字・数字・ハイフン（端はハイフンにしない）、63 文字まで
SLUG_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
SLUG_RULE = (
    "公開用の名前は、英小文字・数字・ハイフンで 63 文字までにしてください（端はハイフンにしない）"
)


def check_slug(slug: str) -> str:
    """公開用の名前を確かめ、前後の空白を除いたものを返す。規則に合わなければ ValueError。"""
    slug = slug.strip()
    if not SLUG_PATTERN.match(slug):
        raise ValueError(SLUG_RULE)
    return slug
