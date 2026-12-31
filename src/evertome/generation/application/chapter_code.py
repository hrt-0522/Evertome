"""章のコードのファイルの一覧（付録に載せる一覧と、コードの検証役に渡す一覧で同じ決まりを使う。#308）。"""

import re
from pathlib import Path
from typing import Any

from evertome.generation.domain.layout import BookPaths, is_tool_output

# 確かめ方のメモ。付録には載せるが、検証役が動かすコードではない
RUN_LOG_NAME = "RUN_LOG.md"


def chapter_code_files(paths: BookPaths, chapter_id: str) -> list[Path]:
    """章のコード（道具が作ったものを除いたすべてのファイル、名前順）。"""
    chapter_dir = paths.code_dir / chapter_id
    if not chapter_dir.is_dir():
        return []
    return sorted(
        path
        for path in chapter_dir.rglob("*")
        if path.is_file() and not is_tool_output(path.relative_to(paths.code_dir))
    )


def names_file(text: str, file: str) -> bool:
    """文がこのファイルの名前を挙げているか（ほかの名前の一部は数えない）。"""
    return bool(re.search(rf"(?<![\w.-]){re.escape(file)}(?![\w.-])", text))


def remove_unused_code(
    paths: BookPaths, design: dict[str, Any], pages: list[str], names: list[str]
) -> list[str]:
    """書く役が要らないと報告したコードを消し、消したファイルを返す（#774）。

    書く役にはファイルを消す道具がない。消すのは受け持ちのページのコードだけで、本文か設計書が
    まだ名前を挙げているものと RUN_LOG.md は残す。
    """
    details = {
        detail["chapter_id"]: detail
        for part in design.get("parts", [])
        for detail in part.get("chapters", [])
    }
    removed = []
    for page in pages:
        draft = paths.draft_path(page)
        text = draft.read_text(encoding="utf-8") if draft.exists() else ""
        used = text + str(details.get(page, ""))
        for path in chapter_code_files(paths, page):
            name = path.relative_to(paths.root).as_posix()
            if name in names and path.name != RUN_LOG_NAME and not names_file(used, path.name):
                path.unlink()
                removed.append(name)
    return removed
