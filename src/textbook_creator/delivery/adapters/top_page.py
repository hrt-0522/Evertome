"""公開用リポジトリのトップに置くファイル（#74）：本の目次、robots.txt、_headers。

- index.html と top.css：公開した本の一覧（catalog.json から作る）。装飾は埋め込まず top.css に置く
  （CSP で埋め込みの装飾を止めているため）
- robots.txt と _headers の X-Robots-Tag：検索に載せない（限定の URL を配る形のため）
- _headers：Cloudflare Pages が読む応答ヘッダーの設定。ほかのサイトの枠に入れさせない、
  ファイルの種類を推測させない、移動先に元のページを教えない。
  Content-Security-Policy（#122）：ページが読み込めるのは同じサイトのファイルだけにする。本のページが
  読むのは自前の CSS・フォント・図の画像と、コードを写すスクリプト（assets/copy-code.js）だけで、
  外のサイトの読み込みも埋め込みのスクリプト・装飾もない（2026-12-10 に公開中の本で確かめた）。
  原稿に外の画像や埋め込みのスクリプトが紛れても、読者のブラウザで動かないようにする
"""

from dataclasses import dataclass
from datetime import datetime
from html import escape

from textbook_creator.delivery.domain.publishing import PublishMetadata

ROBOTS_TXT = "User-agent: *\nDisallow: /\n"

CONTENT_SECURITY_POLICY = "; ".join(
    (
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "img-src 'self'",
        "font-src 'self'",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'none'",
        "frame-ancestors 'none'",
    )
)

HEADERS_FILE = f"""/*
  X-Robots-Tag: noindex, nofollow
  X-Frame-Options: DENY
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Content-Security-Policy: {CONTENT_SECURITY_POLICY}
"""

TOP_CSS = """:root { color:#1c2030;
  background:#fff;
  font-family:system-ui,"Hiragino Sans",sans-serif;
  }
* { box-sizing:border-box;
  }
body { margin:0;
  }
main { width:min(880px, calc(100% - 48px));
  margin:0 auto;
  padding:68px 0 70px;
  }
header { border-bottom:1px solid #e0e4ed;
  padding-bottom:23px;
  margin-bottom:24px;
  }
h1 { font-size:clamp(30px, 4vw, 43px);
  line-height:1.17;
  letter-spacing:-.065em;
  margin:0;
  }
article { background:#f7f8fa;
  border:1px solid #e0e4ed;
  border-radius:14px;
  padding:30px 34px 28px;
  }
h2 { font-size:clamp(21px, 3vw, 28px);
  letter-spacing:-.035em;
  margin:0 0 10px;
  }
p,li { font-size:15px;
  line-height:1.8;
  color:#414a60;
  }
p { margin:0;
  }
.info { display:grid;
  grid-template-columns:1fr;
  gap:16px;
  margin:23px 0 25px;
  border-top:1px solid #e0e4ed;
  padding-top:19px;
  }
h3 { margin:0 0 6px;
  font-size:14px;
  line-height:1.45;
  }
ul { margin:0;
  padding-left:1.2em;
  }
li { margin:0 0 3px;
  }
li::marker {color:#3e63dd;}
a { display:inline-block;
  border-radius:7px;
  background:#3e63dd;
  color:#fff;
  padding:9px 15px;
  text-decoration:none;
  font-weight:650;
  font-size:14px;
  }
a:hover { background:#2f4eb7;
  }
a:focus-visible { outline:2px solid #3e63dd;
  outline-offset:3px;
  }
@media(max-width:600px){main{width:calc(100% - 32px);padding-top:36px;}
  article{padding:22px 20px;}
}
article + article { margin-top: 16px; }
article > a { margin-top: 14px; }
.info + a { margin-top: 0; }
"""


@dataclass(frozen=True)
class PublishedBook:
    slug: str
    title: str
    published_at: str  # ISO 8601

    metadata: PublishMetadata = PublishMetadata()

    def to_json(self) -> dict[str, str | list[str]]:
        return {
            "slug": self.slug,
            "title": self.title,
            "published_at": self.published_at,
            "description": self.metadata.description,
            "audience": self.metadata.audience,
            "goals": list(self.metadata.goals),
        }


def local_date(moment: str) -> str:
    """公開した日（この道具を動かしている計算機の時刻帯で）。

    読めない値は、そのまま先頭の 10 文字。
    """
    try:
        return datetime.fromisoformat(moment).astimezone().date().isoformat()
    except ValueError:
        return moment[:10]


def book_card(book: PublishedBook) -> str:
    metadata = book.metadata
    description = f"<p>{escape(metadata.description)}</p>" if metadata.description else ""
    sections = []
    for label, items in (
        ("対象者", (metadata.audience,) if metadata.audience else ()),
        ("読んだあとにできること", metadata.goals),
    ):
        if items:
            bullets = "".join(f"<li>{escape(item)}</li>" for item in items)
            sections.append(f"<section><h3>{label}</h3><ul>{bullets}</ul></section>")
    info = f'<div class="info">{"".join(sections)}</div>' if sections else ""
    title = escape(book.title)
    return f"""<article>
      <h2>{title}</h2>
      {description}
      {info}
      <a href="{escape(book.slug)}/" aria-label="{title}の目次を開く">
        目次を開く <span aria-hidden="true">→</span>
      </a>
    </article>"""


def top_page(books: list[PublishedBook]) -> str:
    """公開中の本を、確定した要件書の紹介とともに並べる。"""
    cards = "\n".join(book_card(book) for book in sorted(books, key=lambda book: book.title))
    collection = cards or "<p>公開中の本はありません。</p>"
    return f"""<!DOCTYPE html>
<html lang="ja">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="robots" content="noindex, nofollow">
    <title>Reading Room</title>
    <link rel="stylesheet" href="top.css">
  </head>
  <body>
    <main>
      <header><h1 lang="en">Reading Room</h1></header>
      {collection}
    </main>
  </body>
</html>
"""
