"""次に足す ADR の番号を決める（docs/adr/README.md の書き方。#423）。

番号は「main の最後の番号＋1」だけでは決まらない。並行に開いている PR が、まだ main にない
番号を使っているかもしれないからだ。main の docs/adr/ と、開いている PR が足した docs/adr/ の
ファイルを GitHub の API で見て、どちらも使っていない、main の最後より後ろの一番小さい番号を返す。

重なりは tests/docs/test_adr_numbers.py が CI で落とす。この道具は、落ちる前に避けるためのもの。

使い方：`python3 scripts/next_adr_number.py`（gh のログインが要る。REPOSITORY で別のリポジトリ）
"""

import json
import os
import re
import subprocess
import sys
from collections.abc import Iterable

REPOSITORY = os.environ.get("REPOSITORY", "hrt-0522/textbook-creator")
ADR_PATH = re.compile(r"^docs/adr/(\d{4})-[^/]+\.md$")


def adr_numbers(paths: Iterable[str]) -> set[int]:
    """ファイルのパスのうち、ADR のものの番号。"""
    return {int(match[1]) for path in paths if (match := ADR_PATH.match(path))}


def next_number(main: set[int], open_pull_requests: set[int]) -> int:
    """main の最後より後ろで、開いている PR も使っていない一番小さい番号。"""
    number = max(main, default=0) + 1
    while number in open_pull_requests:
        number += 1
    return number


def gh_json(path: str) -> list[dict[str, object]]:
    output = subprocess.run(
        ["gh", "api", f"{path}{'&' if '?' in path else '?'}per_page=100"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return json.loads(output)


def main_paths() -> list[str]:
    entries = gh_json(f"repos/{REPOSITORY}/contents/docs/adr?ref=main")
    return [str(entry["path"]) for entry in entries]


def open_pull_request_paths() -> dict[int, list[str]]:
    pulls = gh_json(f"repos/{REPOSITORY}/pulls?state=open")
    return {
        int(str(pull["number"])): [
            str(file["filename"])
            for file in gh_json(f"repos/{REPOSITORY}/pulls/{pull['number']}/files")
            if file.get("status") in ("added", "renamed")
        ]
        for pull in pulls
    }


def main() -> int:
    main_numbers = adr_numbers(main_paths())
    used: set[int] = set()
    for pull, paths in open_pull_request_paths().items():
        numbers = adr_numbers(paths) - main_numbers
        for number in sorted(numbers):
            print(f"#{pull} が {number:04d} を使っています", file=sys.stderr)
        used |= numbers
    print(f"{next_number(main_numbers, used):04d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
