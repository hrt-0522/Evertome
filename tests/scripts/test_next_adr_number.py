"""次の ADR の番号を決める（scripts/next_adr_number.py。#423）。"""

import importlib.util
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "next_adr_number", REPOSITORY / "scripts" / "next_adr_number.py"
)
assert spec and spec.loader
adr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adr)


def test_numbers_come_from_adr_file_names_only():
    paths = [
        "docs/adr/0067-protect-main-with-ruleset.md",
        "docs/adr/README.md",
        "docs/design/api.md",
        "docs/adr/0070-pr-title-is-the-commit.md",
    ]
    assert adr.adr_numbers(paths) == {67, 70}


def test_the_next_number_skips_numbers_open_pull_requests_use():
    # main は 0067 まで。開いている PR が 0068 と 0070 を使っている
    assert adr.next_number(main={66, 67}, open_pull_requests={68, 70}) == 69


def test_the_next_number_follows_main_when_nothing_is_open():
    assert adr.next_number(main={1, 2, 3}, open_pull_requests=set()) == 4


def test_the_next_number_never_reuses_a_gap_below_main():
    # 番号は決めた順に振る。main の最後より前の空きは使わない
    assert adr.next_number(main={1, 3}, open_pull_requests=set()) == 4
