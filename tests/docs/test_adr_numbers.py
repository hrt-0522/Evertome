"""ADR の番号が重ならず、一覧（docs/adr/README.md）と合っているか（#423）。

並行の PR が同じ番号を使うと、列が main を取り込んだあとの CI で、ここが落ちる。
"""

import re
from collections import Counter
from pathlib import Path

ADR = Path(__file__).resolve().parents[2] / "docs" / "adr"
FILE_PATTERN = re.compile(r"^(\d{4})-[a-z0-9-]+\.md$")
ROW_PATTERN = re.compile(r"^\| \[(\d{4})\]\((\d{4}-[a-z0-9-]+\.md)\) \|", re.MULTILINE)


def adr_files():
    return sorted(path.name for path in ADR.glob("*.md") if path.name != "README.md")


def duplicated_numbers(names):
    counts = Counter(name[:4] for name in names)
    return sorted(number for number, count in counts.items() if count > 1)


def test_every_adr_file_is_named_number_and_english_name():
    assert [name for name in adr_files() if not FILE_PATTERN.match(name)] == []


def test_no_two_adrs_share_a_number():
    assert duplicated_numbers(adr_files()) == []


def test_the_check_finds_a_shared_number():
    names = ["0068-a.md", "0068-b.md", "0069-c.md"]
    assert duplicated_numbers(names) == ["0068"]


def test_the_index_lists_every_adr_once_in_number_order():
    rows = ROW_PATTERN.findall((ADR / "README.md").read_text(encoding="utf-8"))
    assert [file for _, file in rows] == adr_files()
    assert all(file.startswith(number) for number, file in rows)
