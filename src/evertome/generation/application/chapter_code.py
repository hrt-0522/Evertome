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


def unused_code(
    paths: BookPaths, design: dict[str, Any], page: str, leaving: list[str] | None = None
) -> list[str]:
    """本文・設計書・同じページのほかのコードのどれも名前を挙げていないコード（#774）。

    leaving は消すつもりのファイル。これから消えるコードが使っていても、使っているとは数えない。
    """
    files = {
        path.relative_to(paths.root).as_posix(): path
        for path in chapter_code_files(paths, page)
        if path.name != RUN_LOG_NAME
    }
    text = named_by_page(paths, design, page)
    codes = {
        name: path.read_text(encoding="utf-8", errors="replace")
        for name, path in files.items()
        if name not in (leaving or [])
    }
    return [
        name
        for name, path in files.items()
        if not names_file(text, path.name)
        and not any(
            names_file(code, path.name) or re.search(rf"\b{re.escape(path.stem)}\b", code)
            for other, code in codes.items()
            if other != name
        )
    ]


def unused_code_section(paths: BookPaths, design: dict[str, Any], pages: list[str]) -> str:
    """書く役と検査役に渡す、使われていないコードの一覧（なければ空）。"""
    files = [file for page in pages for file in unused_code(paths, design, page)]
    if not files:
        return ""
    return (
        "\n\n## いま使われていないコード\n\n"
        "本文・設計書・ほかのコードのどれも名前を挙げていません。名前を変える前の残りなら、"
        "書く役は報告の removed_files に挙げます（道具が消します）。読者に配るために残すものなら、"
        "本文で使い道に触れます。書く役が直せるので、検査役は【組立】の指摘にしません。\n\n"
        + "\n".join(f"- {file}" for file in files)
    )


def named_by_page(paths: BookPaths, design: dict[str, Any], page: str) -> str:
    """このページの本文と、設計が挙げるコード。

    合格の条件などの文は見ない。「古い名前が残っていない」と書いてあるだけで使っていることになる（#777）。
    """
    draft = paths.draft_path(page)
    names = [draft.read_text(encoding="utf-8")] if draft.exists() else []
    for part in design.get("parts", []):
        for detail in part.get("chapters", []):
            if detail["chapter_id"] != page:
                continue
            if detail.get("listings") is None:
                names.append(str(detail.get("code", "")))  # 掲載コードの欄がない前の設計
            else:
                names += [listing["file"] for listing in detail["listings"]]
    return "\n".join(names)


def remove_unused_code(
    paths: BookPaths, design: dict[str, Any], pages: list[str], names: list[str]
) -> list[str]:
    """書く役が要らないと報告したコードを消し、消したファイルを返す（#774）。

    書く役にはファイルを消す道具がない。消すのは受け持ちのページのコードだけで、本文・設計書・
    残るコードがまだ使っているものと RUN_LOG.md は残す。
    """
    removed = []
    for page in pages:
        for name in unused_code(paths, design, page, leaving=names):
            if name in names:
                (paths.root / name).unlink()
                removed.append(name)
    return removed
