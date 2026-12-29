"""原稿から本のページを組み立てる（決まった手順なので、プログラムで行う）。

- 原稿 manuscript/<章>/draft.html は、本文だけの HTML の断片（見出しは h2 から）
- 出典は本文に {{キー}} と書き、references.tsv に並べる。ここで、本文の初出順に [n] を振り、
  章の終わりに参考文献の一覧を付ける
- 左の目次・前後の章へのリンク・表紙（site/index.html）もここで作る
- 付録（設計書の appendices。原稿は manuscript/appA/ など）も章と同じ形で組む。
  付録の原稿の印には一覧を差し込む（appendix.py）。code/ は site/code/ に写す
- 表紙の本文の原稿（manuscript/index/draft.html）があれば表紙に載せ、<!--TOC--> の位置
  （なければ後ろ）に目次を置く
- コードブロック（<pre>）には「コピー」のボタンを付ける。動きは copy-code.js（site/assets/ に写す）
"""

import html
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from evertome.generation.application.site import appendix, lessons, listings
from evertome.generation.domain.design import TOC_MARKER, VideoBuilder, chapter_numbers
from evertome.generation.domain.layout import COVER_ID, BookPaths, is_appendix

CITATION = re.compile(r"\{\{([A-Za-z0-9][A-Za-z0-9_.-]*)\}\}")


REFERENCES_HEADER = ["キー", "題", "発行元と日付", "URL", "確認日", "補足"]


APPENDIX_PART_TITLE = "付録"


INDEX_ID = COVER_ID  # 表紙の本文の原稿の置き場所（manuscript/index/）


LINK_CLASS = "text-main underline"


COPY_SCRIPT = Path(__file__).resolve().parent / "copy-code.js"


CODE_BLOCK = re.compile(r"<pre\b.*?</pre>", re.S)


COPY_BUTTON = (
    '<button type="button" class="code-copy" aria-label="コードをコピーする" aria-live="polite">'
    "コピー</button>"
)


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
        elif re.search(r"[^\d\s/.年月日〜、,-]", checked_on) or len(checked_on.split()) > 1:
            # 区切りが消えると、補足が確認日につながったまま読者のページに出る
            problems.append(
                f"references.tsv の {key} の確認日が日付だけでない（補足との間のタブを確かめる）"
            )
        references.append(
            Reference(key, title, publisher, tuple(urls.split()), checked_on, " ".join(rest))
        )
    return references, problems


UNSEEN = re.compile(r"(<script\b.*?</script>|<[^>]*>)", re.S)


PRACTICE_DATA = re.compile(r"\bdata-(?:practice|series)=")


def cited_keys(fragment: str) -> list[str]:
    """本文に出てくる順の、重なりのない出典のキー。"""
    return list(dict.fromkeys(CITATION.findall(UNSEEN.sub("", fragment))))


def number_citations(fragment: str, order: list[str]) -> str:
    numbers = {key: index for index, key in enumerate(order, start=1)}

    def replace(match: re.Match[str]) -> str:
        number = numbers.get(match.group(1))
        if number is None:
            return match.group(0)  # 一覧にないキーは残す（機械の検査が見つける）
        return f'<sup><a class="text-main no-underline" href="#ref-{number}">[{number}]</a></sup>'

    # 読者に見える文だけを変える。属性と、部品に渡すデータの中には HTML を入れない
    pieces = UNSEEN.split(fragment)
    pieces[::2] = [CITATION.sub(replace, piece) for piece in pieces[::2]]
    # 問いのデータは文としてそのまま出るので、印を外す。番号は、開いて読む紙面の側に付く
    pieces[1::2] = [
        CITATION.sub("", piece) if PRACTICE_DATA.search(piece) else piece for piece in pieces[1::2]
    ]
    return keep_citations_with_preceding_text("".join(pieces))


CITATION_SEQUENCE = r'(?:<sup><a class="text-main no-underline" href="#ref-\d+">\[\d+\]</a></sup>)+'


DATE_PATTERN = re.compile(r"\d{4}-\d{2}(?:-\d{2})?")


def keep_citations_with_preceding_text(text: str) -> str:
    """出典番号 [n] が行頭に来ないよう、直前の 1 文字と直後の句読点と一緒に改行しない範囲で包む。

    教科書のループの build_site.py と同じ。
    """
    return re.sub(
        r"([^\s>])(" + CITATION_SEQUENCE + r")([。、，．）」]?)",
        r'<span class="cite-group">\1\2\3</span>',
        text,
    )


def keep_dates_on_one_line(text: str) -> str:
    """「2025-07」が「2025-」と「07」に分かれて折り返されないようにする。"""
    return DATE_PATTERN.sub(
        lambda match: f'<span class="whitespace-nowrap">{match.group(0)}</span>', text
    )


def reference_item(number: int, reference: Reference) -> str:
    """「[n] 題 — 発行元と日付」と「URL（確認日）」の行に分ける（URL が複数なら 1 行に 1 つ）。"""
    first_line = html.escape(reference.title)
    if reference.publisher:
        first_line += f" — {keep_dates_on_one_line(html.escape(reference.publisher))}"
    lines = [f'<span class="block">{first_line}</span>']
    links = [anchor(url, html.escape(url), f"break-all {LINK_CLASS}") for url in reference.urls]
    checked = (
        f"（確認日：{keep_dates_on_one_line(html.escape(reference.checked_on))}）"
        if reference.checked_on
        else ""
    )
    if links:
        links[-1] += f" {checked}" if checked else ""
    elif checked:
        links = [checked]
    lines += [f'<span class="block">{link}</span>' for link in links]
    if reference.note:
        lines.append(f'<span class="block text-ink-muted">{html.escape(reference.note)}</span>')
    return (
        f'<li id="ref-{number}" class="grid grid-cols-[2.5em_1fr] text-left">'
        f"<span>[{number}]</span><span>{''.join(lines)}</span></li>"
    )


def references_section(order: list[str], references: dict[str, Reference]) -> str:
    items = [
        reference_item(number, references[key])
        for number, key in enumerate(order, start=1)
        if key in references
    ]
    if not items:
        return ""
    return f'<h2 id="references">参考文献</h2><ol class="references">{"".join(items)}</ol>'


@dataclass(frozen=True)
class ChapterLink:
    id: str
    title: str
    part_title: str
    available: bool  # 原稿があり、ページを作ったか
    number: str = ""  # 表示する番号（章は設計書の並び順、付録は A・B）。#60


def chapter_links(paths: BookPaths, outline: dict[str, Any]) -> list[ChapterLink]:
    """章と付録のページ（読む順）。付録は章の後ろに置く。"""
    numbers = chapter_numbers(outline)
    chapters = [
        ChapterLink(
            chapter["id"],
            chapter["title"],
            part["title"],
            paths.draft_path(chapter["id"]).exists(),
            str(numbers[chapter["id"]]),
        )
        for part in outline.get("parts", [])
        for chapter in part.get("chapters", [])
    ]
    appendices = [
        ChapterLink(
            item["id"],
            item["title"],
            APPENDIX_PART_TITLE,
            paths.draft_path(item["id"]).exists(),
            item["id"].removeprefix("app"),
        )
        for item in outline.get("appendices", [])
    ]
    return chapters + appendices


def page_label(link: ChapterLink) -> str:
    """「第 5 章　題」「付録 A　題」。"""
    kind = "付録" if is_appendix(link.id) else "第"
    suffix = "" if is_appendix(link.id) else " 章"
    return f"{kind} {link.number}{suffix}　{link.title}"


SUBTITLE_SEPARATOR = re.compile(r"\s*[―—]\s*")


HEADING = re.compile(r"<h2\b([^>]*)>(.*?)</h2>", re.S)


SECTION_NUMBER = re.compile(r"((?:\d+|[A-Z])(?:\.\d+)+)[\s　]")


def short_title(title: str) -> str:
    """左の目次に出す題。「題 ― 副題」の副題は省く（ページには全部出す）。"""
    return SUBTITLE_SEPARATOR.split(title, maxsplit=1)[0]


def section_headings(fragment: str) -> tuple[str, list[tuple[str, str]]]:
    """番号の付いた h2 を拾う。id がなければ s<章>-<節> を付ける（左の目次から飛べるように）。"""
    sections: list[tuple[str, str]] = []

    def visit(match: re.Match[str]) -> str:
        attributes, inner = match.group(1), match.group(2)
        text = re.sub(r"<[^>]+>", "", inner).strip()
        number = SECTION_NUMBER.match(text)
        if number is None:
            return match.group(0)
        found = re.search(r'\bid="([^"]+)"', attributes)
        anchor_id = found.group(1) if found else "s" + number.group(1).replace(".", "-")
        if not found:
            attributes = f' id="{anchor_id}"' + attributes
        sections.append((anchor_id, text))
        return f"<h2{attributes}>{inner}</h2>"

    return HEADING.sub(visit, fragment), sections


NAV_ROW = "flex gap-2 rounded-md border-l-4 px-2 py-1 text-ink no-underline"


def nav_row(href: str | None, number: str, label: str, current: bool = False) -> str:
    """番号を幅をそろえた列に置き、題を別の箱に入れる（折り返した行が題の頭にそろう）。"""
    state = "border-accent bg-accent/10 font-bold" if current else "border-transparent"
    hover = "" if current or href is None else " hover:bg-paper"
    muted = " text-ink-muted" if href is None else ""
    cells = (
        f'<span class="w-7 shrink-0 text-right tabular-nums text-ink-muted">{number}</span>'
        f"<span>{label}</span>"
    )
    if href is None:
        return f'<div class="{NAV_ROW} border-transparent{muted}">{cells}</div>'
    aria = ' aria-current="page"' if current else ""
    return f'<a href="{href}"{aria} class="{NAV_ROW} {state}{hover}">{cells}</a>'


def section_row(anchor_id: str, text: str) -> str:
    """今の章の節。番号と題を別の箱に入れ、折り返した行を題の頭にそろえる。"""
    number = SECTION_NUMBER.match(text + " ")
    label = text[number.end() :].strip() if number else text
    cells = (
        f'<span class="shrink-0 tabular-nums">{html.escape(number.group(1))}</span>'
        if number
        else ""
    ) + f"<span>{html.escape(label)}</span>"
    return (
        f'<li><a href="#{anchor_id}" class="flex gap-2 py-0.5 text-ink-muted no-underline '
        f'hover:text-ink">{cells}</a></li>'
    )


def navigation(
    outline: dict[str, Any],
    links: list[ChapterLink],
    prefix: str,
    current: str,
    sections: list[tuple[str, str]] | None = None,
) -> str:
    by_id = {link.id: link for link in links}
    parts = [
        f'<a href="{prefix}index.html" class="mb-3 block font-bold text-ink no-underline">'
        f"{html.escape(outline.get('title', ''))}</a>",
        f"<ul><li>{nav_row(f'{prefix}index.html', '0', '目次', current == '')}</li></ul>",
    ]
    groups = [
        (part["title"], [chapter["id"] for chapter in part.get("chapters", [])])
        for part in outline.get("parts", [])
    ]
    if outline.get("appendices"):
        groups.append((APPENDIX_PART_TITLE, [item["id"] for item in outline["appendices"]]))
    for group_title, page_ids in groups:
        parts.append(
            f'<p class="mb-1 mt-5 font-bold text-ink">{html.escape(group_title)}</p>'
            '<ul class="space-y-0.5">'
        )
        for page_id in page_ids:
            link = by_id[page_id]
            href = f"{prefix}chapters/{link.id}.html" if link.available else None
            row = nav_row(
                href,
                link.number,
                html.escape(short_title(link.title)),
                link.id == current,
            )
            if link.id == current and sections:
                items = "".join(section_row(anchor_id, text) for anchor_id, text in sections)
                row += (
                    '<ul class="mb-1 ml-8 mt-1 space-y-0.5 border-l border-ink-line pl-2">'
                    f"{items}</ul>"
                )
            parts.append(f"<li>{row}</li>")
        parts.append("</ul>")
    return (
        '<nav aria-label="目次" class="hidden w-[300px] shrink-0 overflow-y-auto border-r '
        "border-ink-line bg-white px-4 py-8 text-[14px] leading-snug "
        'lg:sticky lg:top-0 lg:block lg:h-screen">' + "".join(parts) + "</nav>"
    )


def with_copy_buttons(body: str) -> str:
    """コードブロックを枠で包み、右上に「コピー」のボタンを置く（コードの中身は変えない）。"""
    return CODE_BLOCK.sub(
        lambda match: f'<div class="code-block">{COPY_BUTTON}{match.group(0)}</div>', body
    )


def page(
    title: str, book_title: str, assets_href: str, nav: str, body: str, index_href: str
) -> str:
    """1 枚のページ。assets_href は site/assets/ への相対の道（"../assets/" か "assets/"）。"""
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} | {html.escape(book_title)}</title>
<link rel="stylesheet" href="{assets_href}book.css">
<script src="{assets_href}{COPY_SCRIPT.name}" defer></script>
</head>
<body class="bg-white font-sans text-ink">
<div class="flex min-h-screen">
{nav}
<main class="mx-auto w-full max-w-[960px] px-6 py-10 text-[17px] leading-[1.9]">
<a class="{LINK_CLASS} text-[14px] lg:hidden" href="{index_href}">目次</a>
{with_copy_buttons(body)}
</main>
</div>
</body>
</html>
"""


def chapter_header(link: ChapterLink) -> str:
    """道しるべ（目次／部）、小さな「第 N 章」、大きな題。"""
    return (
        '<p class="text-[14px] text-ink-muted">'
        f"{anchor('../index.html', '目次', 'text-main no-underline hover:underline')}"
        f"　／　{html.escape(link.part_title)}</p>"
        '<p class="mt-6 text-[17px] font-bold text-ink-muted">'
        f"{html.escape(kind_label(link))}</p>"
        f'<h1 class="mt-1 mb-8 text-[32px] font-bold leading-snug">{html.escape(link.title)}</h1>'
    )


def kind_label(link: ChapterLink) -> str:
    """章の頭の小さな見出し（「第 5 章」「付録 A」）。"""
    return f"付録 {link.number}" if is_appendix(link.id) else f"第 {link.number} 章"


def page_references(paths: BookPaths, page_id: str) -> tuple[list[Reference], list[str]]:
    references_file = paths.references_path(page_id)
    if not references_file.exists():
        return [], []
    return read_references(references_file.read_text(encoding="utf-8"))


def page_entries(paths: BookPaths, outline: dict[str, Any]) -> list[appendix.PageEntry]:
    return [appendix.PageEntry(link.id, page_label(link)) for link in chapter_links(paths, outline)]


def fill_generated_lists(paths: BookPaths, outline: dict[str, Any], fragment: str) -> str:
    """付録の原稿の印の位置に、プログラムで作る一覧を差し込む。"""
    markers = (appendix.CODE_INDEX_MARKER, appendix.ALL_REFERENCES_MARKER, appendix.GLOSSARY_MARKER)
    if not any(marker in fragment for marker in markers):
        return fragment
    pages = page_entries(paths, outline)
    if appendix.CODE_INDEX_MARKER in fragment:
        fragment = fragment.replace(appendix.CODE_INDEX_MARKER, appendix.code_index(paths, pages))
    if appendix.ALL_REFERENCES_MARKER in fragment:
        listed = appendix.all_references(
            pages, lambda page_id: page_references(paths, page_id)[0], reference_item
        )
        fragment = fragment.replace(appendix.ALL_REFERENCES_MARKER, listed)
    if appendix.GLOSSARY_MARKER in fragment:
        fragment = fragment.replace(appendix.GLOSSARY_MARKER, appendix.glossary(outline, pages))
    return fragment


def citations_and_references(fragment: str, references: list[Reference]) -> tuple[str, bool]:
    """出典番号を振り、参考文献の一覧を後ろに付ける。一覧を付けたかも返す。"""
    order = [key for key in cited_keys(fragment) if key in {r.key for r in references}]
    body = number_citations(fragment, order) + references_section(
        order, {reference.key: reference for reference in references}
    )
    return body, bool(order)


def build_chapter_page(
    paths: BookPaths,
    outline: dict[str, Any],
    chapter_id: str,
    detail: dict[str, Any] | None = None,
    video_builder: VideoBuilder | None = None,
) -> tuple[str, list[str]]:
    """章のページを site/chapters/<章>.html に書く。書いたページと、形の誤りを返す。"""
    links = chapter_links(paths, outline)
    index = next(i for i, link in enumerate(links) if link.id == chapter_id)
    current = links[index]
    draft = paths.draft_path(chapter_id).read_text(encoding="utf-8")
    fragment, sections = section_headings(fill_generated_lists(paths, outline, draft))
    references, problems = page_references(paths, chapter_id)
    body, listing_errors = listings.expand(paths, chapter_id, detail or {}, fragment)
    problems.extend(listing_errors)
    body, issues = lessons.insert(paths, chapter_id, detail or {}, body, video_builder)
    problems.extend(issues)
    # 補足や解答にも出典が付くので、教材を差し込んだあとで番号を振る
    listed = {reference.key for reference in references}
    problems.extend(
        f"教材の出典 {key} が references.tsv にない"
        for key in cited_keys(body)
        if key not in listed and key not in cited_keys(fragment)
    )
    if appendix.ALL_REFERENCES_MARKER in draft:
        # 本文の番号も、全章の一覧の番号にそろえる。同じ一覧を章末に重ねない
        merged, _ = appendix.merged_references(
            page_entries(paths, outline), lambda page_id: page_references(paths, page_id)[0]
        )
        body, has_references = number_citations(body, [r.key for r in merged]), False
    else:
        body, has_references = citations_and_references(body, references)
    if has_references:
        sections = [*sections, ("references", "参考文献")]
    previous_link = next((link for link in reversed(links[:index]) if link.available), None)
    next_link = next((link for link in links[index + 1 :] if link.available), None)
    footer = [anchor("../index.html", "目次に戻る")]
    if previous_link:
        footer.append(
            anchor(f"{previous_link.id}.html", f"前へ：{html.escape(page_label(previous_link))}")
        )
    if next_link:
        footer.append(anchor(f"{next_link.id}.html", f"次へ：{html.escape(page_label(next_link))}"))
    body += (
        '<footer class="mt-16 flex flex-wrap gap-6 border-t border-ink-line pt-6 text-[14px]">'
        + "".join(footer)
        + "</footer>"
    )
    text = page(
        current.title,
        outline.get("title", ""),
        "../assets/",
        navigation(outline, links, "../", chapter_id, sections),
        chapter_header(current) + "\n" + body,
        "../index.html",
    )
    target = paths.page_path(chapter_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return text, problems


def table_of_contents(outline: dict[str, Any], links: list[ChapterLink]) -> str:
    by_id = {link.id: link for link in links}
    groups = [
        (part["title"], [chapter["id"] for chapter in part.get("chapters", [])])
        for part in outline.get("parts", [])
    ]
    if outline.get("appendices"):
        groups.append((APPENDIX_PART_TITLE, [item["id"] for item in outline["appendices"]]))
    sections = []
    for group_title, page_ids in groups:
        rows = []
        for page_id in page_ids:
            link = by_id[page_id]
            label = html.escape(page_label(link))
            title = anchor(f"chapters/{link.id}.html", label) if link.available else label
            rows.append(f'<li class="py-1">{title}</li>')
        sections.append(
            f"<h2>{html.escape(group_title)}</h2>"
            f'<ul class="list-none space-y-0 pl-0">{"".join(rows)}</ul>'
        )
    return "".join(sections)


def build_index(paths: BookPaths, outline: dict[str, Any]) -> str:
    """表紙と目次（site/index.html）。読者に見せるものなので、ループの中の状態（合格など）は出さない。

    表紙の本文の原稿（manuscript/index/draft.html）があれば、要約の代わりに載せる。
    書き出したページを返す（表紙の本文の機械の検査が見る。#80）。
    """
    links = chapter_links(paths, outline)
    contents = table_of_contents(outline, links)
    cover_path = paths.draft_path(INDEX_ID)
    if cover_path.exists():
        cover, _ = section_headings(cover_path.read_text(encoding="utf-8"))
        references, _ = page_references(paths, INDEX_ID)
        cover, _ = citations_and_references(cover, references)
        cover = cover.replace("../chapters/", "chapters/").replace("../images/", "images/")
        content = cover.replace(TOC_MARKER, contents) if TOC_MARKER in cover else cover + contents
    else:
        content = f"<p>{html.escape(outline.get('summary', ''))}</p>" + contents
    body = (
        f'<h1 class="mb-6 text-[32px] font-bold leading-snug">'
        f"{html.escape(outline.get('title', ''))}</h1>" + content
    )
    text = page(
        "目次",
        outline.get("title", ""),
        "assets/",
        navigation(outline, links, "", ""),
        body,
        "index.html",
    )
    paths.build_dir.mkdir(parents=True, exist_ok=True)
    (paths.build_dir / "index.html").write_text(text, encoding="utf-8")
    return text


def build_all_pages(
    paths: BookPaths,
    outline: dict[str, Any],
    parts: list[dict[str, Any]] | None = None,
    video_builder: VideoBuilder | None = None,
) -> dict[str, tuple[str, list[str]]]:
    """原稿のあるすべての章のページと表紙を組み直す（作りを変えたとき、古いページを残さない）。

    章の ID → （ページ、形の誤り）を返す。表紙の本文の原稿があれば、index → 目次のページも入れる。
    """
    details = {c["chapter_id"]: c for part in parts or [] for c in part.get("chapters", [])}
    built = {
        link.id: build_chapter_page(paths, outline, link.id, details.get(link.id), video_builder)
        for link in chapter_links(paths, outline)
        if link.available
    }
    index_page = build_index(paths, outline)
    if paths.draft_path(INDEX_ID).exists():
        built[INDEX_ID] = (index_page, [])
    appendix.publish_code(paths)
    copy_script(paths)
    return built


def copy_script(paths: BookPaths) -> None:
    """コピーのボタンのスクリプトを site/assets/ に写す（変わったときだけ）。"""
    target = paths.stylesheet_path.parent / COPY_SCRIPT.name
    if target.exists() and target.read_bytes() == COPY_SCRIPT.read_bytes():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(COPY_SCRIPT, target)
