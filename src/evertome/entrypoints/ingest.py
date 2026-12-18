"""指定資料群に UTF-8 の原文を取り込む運用コマンド。"""

import argparse
from pathlib import Path

from evertome.generation.adapters.source_rag import Index


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("collection")
    parser.add_argument("document")
    commands = parser.add_subparsers(dest="action", required=True)
    put = commands.add_parser("put", help="版・本文・閲覧者を一括置換")
    put.add_argument("version")
    put.add_argument("file", type=Path)
    put.add_argument("readers", nargs="+")
    commands.add_parser("delete", help="資料・閲覧権・索引を削除")
    args = parser.parse_args(argv)
    index = Index(args.database, "")
    if args.action == "delete":
        index.delete(args.collection, args.document)
        return
    pages = args.file.read_text(encoding="utf-8").split("\f")
    index.put(args.collection, args.document, args.version, args.readers, pages)


if __name__ == "__main__":
    main()
