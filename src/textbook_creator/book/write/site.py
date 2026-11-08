"""原稿から本のページを組み立てる（決まった手順なので、プログラムで行う）。

- 原稿 manuscript/<章>/draft.html は、本文だけの HTML の断片（見出しは h2 から）
- 出典は本文に {{キー}} と書き、references.tsv に並べる。ここで、本文の初出順に [n] を振り、
  章の終わりに参考文献の一覧を付ける
- 左の目次・前後の章へのリンク・表紙（site/index.html）もここで作る
"""

import html
import re
from dataclasses import dataclass
from typing import Any

from textbook_creator.book.workspace import BookPaths

CITATION = re.compile(r"\{\{([A-Za-z0-9][A-Za-z0-9_.-]*)\}\}")
REFERENCES_HEADER = ["キー", "題", "発行元と日付", "URL", "確認日", "補足"]


LINK_CLASS = "text-main underline"
TITLE_CLASS = "text-[32px] font-bold leading-snug"
PART_CLASS = "text-[22px] font-bold"


def anchor(href: str, label: str, css_class: str = LINK_CLASS) -> str:
    """リンク。label はもう HTML として安全な文字列を渡す。"""
    return f'<a class="{css_class}" href="{html.escape(href)}">{label}</a>'


@dataclass(frozen=True)
class Reference:
    key: str
    title: str
    publisher: str
    urls: tuple[str, ...]
    checked_on: str
    note: str = ""


def read_references(text: str) -> tuple[list[Reference], list[str]]:
    """references.tsv を読む。形の誤りは problems に入れる。"""
    references: list[Reference] = []
    problems: list[str] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.split("\t", 1)[0] == REFERENCES_HEADER[0]:
            continue
        fields = line.split("\t")
        if len(fields) < 5:
            problems.append(
                f"references.tsv の {line_number} 行目の欄が足りない（タブ区切りで 5 つ以上）"
            )
            continue
        key, title, publisher, urls, checked_on, *rest = (field.strip() for field in fields)
        if not urls:
            problems.append(f"references.tsv の {key} に URL がない")
        if not checked_on:
            problems.append(f"references.tsv の {key} に確認日がない")
        references.append(
            Reference(key, title, publisher, tuple(urls.split()), checked_on, " ".join(rest))
        )
    return references, problems


def cited_keys(fragment: str) -> list[str]:
    """本文に出てくる順の、重なりのない出典のキー。"""
    return list(dict.fromkeys(CITATION.findall(fragment)))


def number_citations(fragment: str, order: list[str]) -> str:
    numbers = {key: index for index, key in enumerate(order, start=1)}

    def replace(match: re.Match[str]) -> str:
        number = numbers.get(match.group(1))
        if number is None:
            return match.group(0)  # 一覧にないキーは残す（機械の検査が見つける）
        return f'<a class="cite text-main" href="#ref-{number}">[{number}]</a>'

    return CITATION.sub(replace, fragment)


def references_section(order: list[str], references: dict[str, Reference]) -> str:
    items = []
    for number, key in enumerate(order, start=1):
        reference = references.get(key)
        if reference is None:
            continue
        links = " ".join(
            anchor(url, html.escape(url), f"break-all {LINK_CLASS}") for url in reference.urls
        )
        checked_on = html.escape(reference.checked_on)
        items.append(
            f'<li id="ref-{number}" class="pl-1">[{number}] {html.escape(reference.title)}'
            f" — {html.escape(reference.publisher)}<br>{links}（確認日 {checked_on}）</li>"
        )
    if not items:
        return ""
    return (
        '<section class="mt-14 border-t border-ink-line pt-2">'
        '<h2 id="references" class="mt-6">参考文献</h2>'
        f'<ol class="mt-4 space-y-3 text-[14px] leading-relaxed">{"".join(items)}</ol>'
        "</section>"
    )


@dataclass(frozen=True)
class ChapterLink:
    id: str
    title: str
    available: bool  # 原稿があり、ページを作ったか


def chapter_links(paths: BookPaths, outline: dict[str, Any]) -> list[ChapterLink]:
    return [
        ChapterLink(chapter["id"], chapter["title"], paths.draft_path(chapter["id"]).exists())
        for part in outline.get("parts", [])
        for chapter in part.get("chapters", [])
    ]


def navigation(outline: dict[str, Any], links: list[ChapterLink], prefix: str, current: str) -> str:
    rows = [f'<li><a class="font-bold" href="{prefix}index.html">0　目次</a></li>']
    by_id = {link.id: link for link in links}
    for part in outline.get("parts", []):
        rows.append(f'<li class="mt-4 text-ink-muted">{html.escape(part["title"])}</li>')
        for chapter in part.get("chapters", []):
            link = by_id[chapter["id"]]
            label = html.escape(f"{chapter_number(link.id)}　{link.title}")
            if link.available:
                weight = " font-bold text-main" if link.id == current else ""
                href = f"{prefix}chapters/{link.id}.html"
                rows.append(f"<li>{anchor(href, label, f'block py-0.5{weight}')}</li>")
            else:
                rows.append(f'<li class="py-0.5 text-ink-muted">{label}</li>')
    return (
        '<nav aria-label="目次" class="hidden w-[280px] shrink-0 overflow-y-auto border-r '
        "border-ink-line bg-paper px-5 py-8 text-[14px] leading-relaxed "
        'lg:block lg:sticky lg:top-0 lg:h-screen">'
        f"<ul>{''.join(rows)}</ul></nav>"
    )


def chapter_number(chapter_id: str) -> str:
    digits = chapter_id.removeprefix("ch")
    return str(int(digits)) if digits.isdigit() else chapter_id


def page(title: str, book_title: str, stylesheet: str, nav: str, body: str, index_href: str) -> str:
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} | {html.escape(book_title)}</title>
<link rel="stylesheet" href="{stylesheet}">
</head>
<body class="bg-white font-sans text-ink">
<div class="flex min-h-screen">
{nav}
<main class="mx-auto w-full max-w-[960px] px-6 py-10 text-[17px] leading-[1.9]">
<a class="{LINK_CLASS} text-[14px] lg:hidden" href="{index_href}">目次</a>
{body}
</main>
</div>
</body>
</html>
"""


def build_chapter_page(
    paths: BookPaths, outline: dict[str, Any], chapter_id: str
) -> tuple[str, list[str]]:
    """章のページを site/chapters/<章>.html に書く。書いたページと、形の誤りを返す。"""
    links = chapter_links(paths, outline)
    index = next(i for i, link in enumerate(links) if link.id == chapter_id)
    current = links[index]
    fragment = paths.draft_path(chapter_id).read_text(encoding="utf-8")
    references_file = paths.references_path(chapter_id)
    references, problems = (
        read_references(references_file.read_text(encoding="utf-8"))
        if references_file.exists()
        else ([], [])
    )
    order = [key for key in cited_keys(fragment) if key in {r.key for r in references}]
    body = number_citations(fragment, order) + references_section(
        order, {reference.key: reference for reference in references}
    )
    previous_link = next((link for link in reversed(links[:index]) if link.available), None)
    next_link = next((link for link in links[index + 1 :] if link.available), None)
    footer = [anchor("../index.html", "目次に戻る")]
    if previous_link:
        footer.append(
            anchor(f"{previous_link.id}.html", f"前の章：{html.escape(previous_link.title)}")
        )
    if next_link:
        footer.append(anchor(f"{next_link.id}.html", f"次の章：{html.escape(next_link.title)}"))
    body += (
        '<footer class="mt-16 flex flex-wrap gap-6 border-t border-ink-line pt-6 text-[14px]">'
        + "".join(footer)
        + "</footer>"
    )
    heading = (
        f'<h1 class="{TITLE_CLASS}">'
        f"第 {chapter_number(chapter_id)} 章　{html.escape(current.title)}</h1>"
    )
    text = page(
        current.title,
        outline.get("title", ""),
        "../assets/book.css",
        navigation(outline, links, "../", chapter_id),
        heading + "\n" + body,
        "../index.html",
    )
    target = paths.page_path(chapter_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return text, problems


def build_index(paths: BookPaths, outline: dict[str, Any], statuses: dict[str, str]) -> None:
    """表紙と目次（site/index.html）。statuses は章の ID → 状態の表示。"""
    links = chapter_links(paths, outline)
    by_id = {link.id: link for link in links}
    sections = []
    for part in outline.get("parts", []):
        rows = []
        for chapter in part.get("chapters", []):
            link = by_id[chapter["id"]]
            label = html.escape(f"第 {chapter_number(link.id)} 章　{link.title}")
            title = anchor(f"chapters/{link.id}.html", label) if link.available else label
            status = html.escape(statuses.get(link.id, ""))
            rows.append(
                f'<li class="flex justify-between gap-4 py-1"><span>{title}</span>'
                f'<span class="shrink-0 text-[14px] text-ink-muted">{status}</span></li>'
            )
        sections.append(
            f'<section class="mt-10"><h2 class="{PART_CLASS}">{html.escape(part["title"])}</h2>'
            f'<ul class="mt-3 list-none pl-0">{"".join(rows)}</ul></section>'
        )
    body = (
        f'<h1 class="{TITLE_CLASS}">{html.escape(outline.get("title", ""))}</h1>'
        f'<p class="mt-4">{html.escape(outline.get("summary", ""))}</p>' + "".join(sections)
    )
    text = page(
        "目次",
        outline.get("title", ""),
        "assets/book.css",
        navigation(outline, links, "", ""),
        body,
        "index.html",
    )
    paths.site_dir.mkdir(parents=True, exist_ok=True)
    (paths.site_dir / "index.html").write_text(text, encoding="utf-8")
