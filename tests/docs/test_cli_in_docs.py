"""文書に書いた `evertome <サブコマンド>` が、今の CLI に本当にあるか（#482）。

まだ無いコマンドを手順書に書くと、読んだ人がそのとおりに打って詰まる。
これから作る CLI の設計（docs/design/clients/）と、時点の記録（ADR・経緯・ロードマップ）は除く。
"""

import re
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
CLI = REPOSITORY / "src" / "evertome" / "entrypoints" / "cli.py"
# まだ無いものを書いてよい文書（これからの設計と、その時点の記録）
FUTURE_OR_RECORD = ("docs/design/clients/", "docs/adr/", "docs/history.md", "docs/product/roadmap/")


def subcommands() -> set[str]:
    return set(re.findall(r'add_parser\(\s*"([a-z-]+)"', CLI.read_text(encoding="utf-8")))


def documents() -> list[Path]:
    paths = [REPOSITORY / "README.md", *sorted((REPOSITORY / "docs").rglob("*.md"))]
    paths += sorted((REPOSITORY / "src" / "evertome" / "manual").rglob("*.md"))
    return [
        path
        for path in paths
        if not path.relative_to(REPOSITORY).as_posix().startswith(FUTURE_OR_RECORD)
    ]


def test_subcommands_are_read_from_the_cli():
    assert {"serve", "worker", "launchd", "loop"} <= subcommands()


def test_documents_name_only_existing_subcommands():
    known = subcommands()
    missing = []
    for path in documents():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            for name in re.findall(r"\bevertome ([a-z][a-z-]*)", line):
                if name not in known:
                    where = path.relative_to(REPOSITORY)
                    missing.append(f"{where}:{number}：evertome {name}")
    assert not missing, "CLI にないコマンドを書いている：\n" + "\n".join(missing)
