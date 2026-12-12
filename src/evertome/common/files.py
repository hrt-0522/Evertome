"""ファイルの読み書きの共通処理。

状態のファイルは「一時ファイルに書いてから置き換える」で書く。
途中でプロセスが落ちても、壊れたファイルを残さないため。
"""

import hashlib
import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def now_iso() -> str:
    """ミリ秒までの UTC 時刻（ISO 8601）。スパンと状態のファイルで共通に使う。"""
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def write_json_atomic(path: Path, data: Any) -> None:
    """一時ファイルに書いてから置き換える。

    一時ファイルの名前は書くたびに変える（プロセス番号と乱数）。同じ名前だと、2 つのプロセスが
    同時に書いたときに中身が混ざり、壊れたファイルで置き換えてしまう。
    ただし「読む → 変える → 書く」のあいだに割り込まれて更新が消えるのは、これでは防げない。
    それは書く側が本ごとのロック（domain/ports.py の StateLock）で囲んで防ぐ。
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    try:
        temporary_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary_path, path)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise


def read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def append_json_line(path: Path, record: Any) -> None:
    """1 行 1 件で追記する。追記だけなので、読む側は前回の位置から先だけを読める。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        file.flush()


def file_stamps(paths: list[Path], excluding: list[Path] | None = None) -> dict[str, float | str]:
    """守るファイルとフォルダの更新時刻（フォルダは中のファイルすべて）。

    excluding に入るファイル（そのフォルダの中のものも）は見ない。
    """
    skipped = [path.resolve() for path in excluding or []]

    def skip(path: Path) -> bool:
        resolved = path.resolve()
        return any(resolved == other or resolved.is_relative_to(other) for other in skipped)

    stamps: dict[str, float | str] = {}
    for path in paths:
        if skip(path):
            continue
        if path.is_dir():
            for file in sorted(item for item in path.rglob("*") if item.is_file()):
                if not skip(file):
                    stamps[str(file)] = file.stat().st_mtime
        elif path.exists():
            stamps[str(path)] = path.stat().st_mtime
        else:
            stamps[str(path)] = "missing"
    return stamps


def changed_stamps(before: dict[str, float | str], after: dict[str, float | str]) -> list[str]:
    """2 つの file_stamps の間で、足された・消えた・変わったファイル。"""
    return sorted(
        name for name in before.keys() | after.keys() if before.get(name) != after.get(name)
    )


def digest(data: Any) -> str:
    text = json.dumps(data, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
