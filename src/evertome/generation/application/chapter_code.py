"""章のコードのファイルの一覧（付録に載せる一覧と、コードの検証役に渡す一覧で同じ決まりを使う。#308）。"""

from pathlib import Path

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
