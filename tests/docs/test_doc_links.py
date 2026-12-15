"""文書の中の相対リンクが、実在するファイルを指しているか（#551）。

ファイルを動かしたり消したりしたときに、文書のリンクだけが古いまま残るのを止める。
外のサイト（https: など）と、ページの中の見出しへのリンク（#…）は見ない。
"""

import re
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
DOCUMENT_FOLDERS = [
    REPOSITORY / "docs",
    REPOSITORY / "src" / "evertome" / "manual",
]
TOP_LEVEL_DOCUMENTS = [REPOSITORY / "README.md"]
LINK_PATTERN = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")
SCHEME_PATTERN = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def markdown_files() -> list[Path]:
    files = list(TOP_LEVEL_DOCUMENTS)
    for folder in DOCUMENT_FOLDERS:
        files.extend(sorted(folder.rglob("*.md")))
    return files


def broken_links(document: Path) -> list[str]:
    text = document.read_text(encoding="utf-8")
    broken = []
    for match in LINK_PATTERN.finditer(text):
        target = match.group(1)
        if SCHEME_PATTERN.match(target) or target.startswith("/"):
            continue
        if not (document.parent / target).exists():
            line_number = text.count("\n", 0, match.start()) + 1
            broken.append(f"{document.relative_to(REPOSITORY)}:{line_number}: {target}")
    return broken


def test_link_pattern_finds_relative_links_and_skips_others():
    text = "[a](x.md) [b](../y.md#head) [c](https://example.com) [d](#top) [e](/guide)"
    targets = [match.group(1) for match in LINK_PATTERN.finditer(text)]
    assert [target for target in targets if not SCHEME_PATTERN.match(target)] == [
        "x.md",
        "../y.md",
        "/guide",
    ]


def test_relative_links_in_documents_point_to_existing_files():
    broken = [link for document in markdown_files() for link in broken_links(document)]
    assert broken == []
