"""付録に差し込む一覧（決まった手順なので、プログラムで作る）。

付録の原稿に次の印を書くと、ページを組むときに、その位置へ一覧を差し込む。

- <!--CODE-INDEX-->：code/ の章ごとのファイルの一覧（site/code/ に写したファイルへのリンク）
- <!--ALL-REFERENCES-->：全章の参考文献を 1 つにまとめた一覧（どのページで使ったかを添える）
- <!--GLOSSARY-->：設計書の用語集（用語・説明・最初に定義する章）
"""

import ast
import html
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from textbook_creator.domain.layout import BookPaths

CODE_INDEX_MARKER = "<!--CODE-INDEX-->"


ALL_REFERENCES_MARKER = "<!--ALL-REFERENCES-->"


GLOSSARY_MARKER = "<!--GLOSSARY-->"


IGNORED_NAMES = ("__pycache__", ".ruff_cache", ".pytest_cache", ".venv", ".DS_Store", "*.pyc")


@dataclass(frozen=True)
class PageEntry:
    """一覧に載せるページ（章と付録）。"""

    id: str
    label: str  # 「第 5 章　題」「付録 A　題」


def is_ignored(path: Path) -> bool:
    return any(part in IGNORED_NAMES for part in path.parts) or path.suffix == ".pyc"


def code_files(paths: BookPaths, chapter_id: str) -> list[Path]:
    chapter_dir = paths.code_dir / chapter_id
    if not chapter_dir.is_dir():
        return []
    return sorted(
        path
        for path in chapter_dir.rglob("*")
        if path.is_file() and not is_ignored(path.relative_to(paths.code_dir))
    )


def first_docstring_line(path: Path) -> str:
    """Python のファイルなら、モジュールの説明の 1 行目（ファイルの役割として載せる）。"""
    if path.suffix != ".py":
        return ""
    try:
        docstring = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8")))
    except (SyntaxError, UnicodeDecodeError, ValueError):
        return ""
    return docstring.strip().splitlines()[0] if docstring else ""


def code_index(paths: BookPaths, pages: list[PageEntry]) -> str:
    """章ごとに、コードのファイルと役割の表を作る（ファイルは site/code/ の写しを開く）。"""
    sections = []
    for entry in pages:
        files = code_files(paths, entry.id)
        if not files:
            continue
        rows = []
        for path in files:
            relative = path.relative_to(paths.code_dir).as_posix()
            link = (
                f'<a class="text-main underline" href="../code/{html.escape(relative)}">'
                f"{html.escape(relative)}</a>"
            )
            rows.append(
                f"<tr><td>{link}</td><td>{html.escape(first_docstring_line(path))}</td></tr>"
            )
        sections.append(
            f"<h3>{html.escape(entry.label)}</h3>"
            "<table><thead><tr><th>ファイル</th><th>役割</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>"
        )
    return "".join(sections)


def all_references(
    pages: list[PageEntry],
    references_of: Callable[[str], list[Any]],
    render_item: Callable[[int, Any], str],
) -> str:
    """全ページの参考文献を、キーごとに 1 つにまとめて題の順に並べる。使ったページを添える。"""
    first_seen: dict[str, Any] = {}
    used_in: dict[str, list[str]] = {}
    for entry in pages:
        for reference in references_of(entry.id):
            first_seen.setdefault(reference.key, reference)
            used_in.setdefault(reference.key, [])
            if entry.label not in used_in[reference.key]:
                used_in[reference.key].append(entry.label)
    ordered = sorted(first_seen.values(), key=lambda reference: reference.title.casefold())
    items = []
    for number, reference in enumerate(ordered, start=1):
        item = render_item(number, reference)
        pages_line = (
            '<span class="block text-ink-muted">使ったページ：'
            f"{html.escape('、'.join(used_in[reference.key]))}</span>"
        )
        items.append(item.replace("</span></li>", pages_line + "</span></li>", 1))
    return f'<ol class="references">{"".join(items)}</ol>'


def glossary(outline: dict[str, Any], pages: list[PageEntry]) -> str:
    """設計書の用語集の表（最初に定義する章へのリンク付き）。"""
    labels = {entry.id: entry.label for entry in pages}
    rows = []
    for term in sorted(outline.get("glossary", []), key=lambda term: term["term"].casefold()):
        chapter_id: str = term.get("first_chapter", "")
        label = labels[chapter_id] if chapter_id in labels else chapter_id
        where = (
            f'<a class="text-main underline" href="{html.escape(chapter_id)}.html">'
            f"{html.escape(label)}</a>"
            if chapter_id in labels
            else html.escape(label)
        )
        rows.append(
            f"<tr><td>{html.escape(term['term'])}</td>"
            f"<td>{html.escape(term['definition'])}</td><td>{where}</td></tr>"
        )
    return (
        "<table><thead><tr><th>用語</th><th>説明</th><th>最初に定義する章</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def publish_code(paths: BookPaths) -> None:
    """code/ を書き出し先の code/ に写す（付録のコードの一覧からリンクする）。

    書き出すたびに呼ばれるので、変わったファイルだけを写し、元にないファイルだけを消す。
    """
    target = paths.build_dir / "code"
    wanted: set[Path] = set()
    if paths.code_dir.is_dir():
        for source in paths.code_dir.rglob("*"):
            relative = source.relative_to(paths.code_dir)
            if not source.is_file() or is_ignored(relative):
                continue
            wanted.add(relative)
            destination = target / relative
            if destination.exists() and destination.read_bytes() == source.read_bytes():
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
    if target.exists():
        for published in sorted(target.rglob("*"), reverse=True):
            relative = published.relative_to(target)
            if published.is_file() and relative not in wanted:
                published.unlink()
            elif published.is_dir() and not any(published.iterdir()):
                published.rmdir()
