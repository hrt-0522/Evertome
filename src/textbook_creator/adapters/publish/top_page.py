"""公開用リポジトリのトップに置くファイル（#74）：本の目次、robots.txt、_headers。

- index.html：公開した本の一覧（catalog.json から作る）
- robots.txt と _headers の X-Robots-Tag：検索に載せない（限定の URL を配る形のため）
- _headers：Cloudflare Pages が読む応答ヘッダーの設定。ほかのサイトの枠に入れさせない、
  ファイルの種類を推測させない、移動先に元のページを教えない
"""

from dataclasses import dataclass
from datetime import datetime
from html import escape

ROBOTS_TXT = "User-agent: *\nDisallow: /\n"

HEADERS_FILE = """/*
  X-Robots-Tag: noindex, nofollow
  X-Frame-Options: DENY
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
"""


@dataclass(frozen=True)
class PublishedBook:
    slug: str
    title: str
    published_at: str  # ISO 8601

    def to_json(self) -> dict[str, str]:
        return {"slug": self.slug, "title": self.title, "published_at": self.published_at}


def local_date(moment: str) -> str:
    """公開した日（この道具を動かしている計算機の時刻帯で）。

    読めない値は、そのまま先頭の 10 文字。
    """
    try:
        return datetime.fromisoformat(moment).astimezone().date().isoformat()
    except ValueError:
        return moment[:10]


def top_page(books: list[PublishedBook]) -> str:
    """本の目次のページ。題は人が付けたものなので、HTML として読まれないように直す。"""
    items = "\n".join(
        f'      <li><a href="{escape(book.slug)}/">{escape(book.title)}</a>'
        f'<span class="date">{escape(local_date(book.published_at))}</span></li>'
        for book in sorted(books, key=lambda book: book.title)
    )
    return f"""<!DOCTYPE html>
<html lang="ja">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="robots" content="noindex, nofollow">
    <title>教科書</title>
    <style>
      body {{ font-family: "Hiragino Sans", "Noto Sans JP", sans-serif; max-width: 40rem;
             margin: 4rem auto; padding: 0 1.25rem; line-height: 1.8; color: #1e293b; }}
      h1 {{ font-size: 1.5rem; }}
      ul {{ list-style: none; padding: 0; }}
      li {{ display: flex; justify-content: space-between; gap: 1rem;
           padding: 0.75rem 0; border-bottom: 1px solid #e2e8f0; }}
      a {{ color: #0e7490; font-weight: 600; }}
      .date {{ color: #64748b; font-size: 0.875rem; }}
    </style>
  </head>
  <body>
    <h1>教科書</h1>
    <ul>
{items}
    </ul>
  </body>
</html>
"""
