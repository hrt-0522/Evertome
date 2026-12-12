"""揃える文書の一覧（docs/README.md の「揃える文書（目次）」）に抜けがないか（#177）。

文書一式は標準の型の 32 本で、ほかのアプリにも同じ表を持ち込む。書き忘れと
「要らないと決めたもの」を区別するため、どの行の「場所」にも次のどれかを書く。

- ある：文書へのリンク（リンク先が実在すること）
- まだ：`まだ：#Issue の番号`
- 要らない：`要らない：理由`（理由が空でないこと）

あわせて、表の中のリンクが全部実在すること、行が減っていないことを確かめる。
"""

import re
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]
DOCS = REPOSITORY / "docs"
README = DOCS / "README.md"
CATALOG_HEADING = "## 揃える文書（目次）"
EXPECTED_ROWS = 35

LINK = re.compile(r"\[[^\]]*\]\((?P<target>[^)#\s]+)(?:#[^)]*)?\)")
NOT_YET = re.compile(r"まだ[:：]\s*#\d+")
NOT_NEEDED = re.compile(r"要らない[:：]\s*\S")


def catalog_rows() -> list[dict[str, str]]:
    """目次の表を、見出しの名前をキーにした行の一覧にする。"""
    text = README.read_text(encoding="utf-8")
    assert CATALOG_HEADING in text, f"docs/README.md に「{CATALOG_HEADING}」がない"
    section = text.split(CATALOG_HEADING, 1)[1].split("\n## ", 1)[0]
    table_lines = [line for line in section.splitlines() if line.startswith("|")]
    header = [cell.strip() for cell in table_lines[0].strip("|").split("|")]
    rows: list[dict[str, str]] = []
    for line in table_lines[2:]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        rows.append(dict(zip(header, cells, strict=True)))
    return rows


def local_links(cell: str) -> list[str]:
    return [
        match.group("target")
        for match in LINK.finditer(cell)
        if not match.group("target").startswith(("http://", "https://"))
    ]


def test_catalog_keeps_every_row() -> None:
    """行は消さない（要らない文書も理由を書いて残す）。"""
    assert len(catalog_rows()) == EXPECTED_ROWS


@pytest.mark.parametrize("row", catalog_rows(), ids=lambda row: row["文書"])
def test_every_row_has_a_place_or_a_reason(row: dict[str, str]) -> None:
    place = row["場所"]
    has_document = bool(local_links(place))
    assert has_document or NOT_YET.search(place) or NOT_NEEDED.search(place), (
        f"「{row['文書']}」の場所に、リンク・「まだ：#番号」・「要らない：理由」のどれもない"
    )


@pytest.mark.parametrize("row", catalog_rows(), ids=lambda row: row["文書"])
def test_linked_documents_exist(row: dict[str, str]) -> None:
    missing = [target for target in local_links(row["場所"]) if not (DOCS / target).exists()]
    assert not missing, f"「{row['文書']}」のリンク先がない：{missing}"
