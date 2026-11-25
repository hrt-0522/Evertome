"""要件定義の資料の置き場（#71）。

- <本>/requirements/resources/<名前>：置かれたファイル（そのまま）
- <本>/requirements/extracted/<名前>.txt：PDF を文字に起こしたもの（エージェントが読む）
- <本>/requirements/extracted/<名前>.json：文字に起こしたときの記録（元のファイルの大きさと
  更新時刻・ページ数・読めなかった理由）。元が変わっていたら起こし直す

画面を通さずに置かれたファイル（今までの本）も、一覧を作るときに読める形にする。
"""

import os
from pathlib import Path
from typing import Any

from textbook_creator.adapters.documents.pdf_text import PdfReadError, pdf_pages_text
from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.domain.resources import (
    OTHER_NOTE,
    SNIFF_BYTES,
    Resource,
    check_resource_name,
    resource_kind,
)


class ResourceStore:
    def __init__(self, requirements_dir: Path) -> None:
        self.dir = requirements_dir
        self.resources_dir = requirements_dir / "resources"
        self.extracted_dir = requirements_dir / "extracted"

    def resources(self) -> list[Resource]:
        if not self.resources_dir.is_dir():
            return []
        return [
            self.describe(path)
            for path in sorted(self.resources_dir.iterdir(), key=lambda item: item.name)
            if path.is_file() and not path.name.startswith(".")
        ]

    def save(self, name: str, data: bytes) -> Resource:
        name = check_resource_name(name)
        self.resources_dir.mkdir(parents=True, exist_ok=True)
        target = self.resources_dir / name
        temporary = self.resources_dir / f".{name}.uploading"
        temporary.write_bytes(data)
        os.replace(temporary, target)
        self.forget_extracted(name)
        return self.describe(target)

    def remove(self, name: str) -> None:
        name = check_resource_name(name)
        target = self.resources_dir / name
        if not target.is_file():
            raise KeyError(name)
        target.unlink()
        self.forget_extracted(name)

    # ---- 読める形にする ----

    def text_path(self, name: str) -> Path:
        return self.extracted_dir / f"{name}.txt"

    def record_path(self, name: str) -> Path:
        return self.extracted_dir / f"{name}.json"

    def forget_extracted(self, name: str) -> None:
        self.text_path(name).unlink(missing_ok=True)
        self.record_path(name).unlink(missing_ok=True)

    def describe(self, path: Path) -> Resource:
        stat = path.stat()
        with path.open("rb") as handle:
            head = handle.read(SNIFF_BYTES)
        kind = resource_kind(path.name, head)
        relative = path.relative_to(self.dir).as_posix()
        if kind == "pdf":
            return self.describe_pdf(path, stat.st_size, stat.st_mtime_ns)
        if kind == "other":
            return Resource(path.name, stat.st_size, kind, False, None, note=OTHER_NOTE)
        return Resource(path.name, stat.st_size, kind, True, relative)

    def describe_pdf(self, path: Path, size: int, modified_ns: int) -> Resource:
        record = read_json(self.record_path(path.name))
        if (
            not record
            or record.get("source_size") != size
            or record.get("source_modified_ns") != modified_ns
            or (record.get("readable") and not self.text_path(path.name).exists())
        ):
            record = self.extract(path, size, modified_ns)
        readable = bool(record.get("readable"))
        text_path = self.text_path(path.name).relative_to(self.dir).as_posix()
        return Resource(
            path.name,
            size,
            "pdf",
            readable,
            text_path if readable else None,
            pages=record.get("pages"),
            empty_pages=record.get("empty_pages", 0),
            note=record.get("note", ""),
        )

    def extract(self, path: Path, size: int, modified_ns: int) -> dict[str, Any]:
        """PDF を文字に起こし、記録を書く。"""
        self.extracted_dir.mkdir(parents=True, exist_ok=True)
        self.text_path(path.name).unlink(missing_ok=True)
        record: dict[str, Any] = {"source_size": size, "source_modified_ns": modified_ns}
        try:
            pages = pdf_pages_text(path)
        except PdfReadError as error:
            record |= {"readable": False, "pages": None, "note": f"PDF を開けませんでした：{error}"}
        else:
            empty = sum(1 for text in pages if not text)
            record |= {"pages": len(pages), "empty_pages": empty}
            if empty == len(pages):
                record |= {
                    "readable": False,
                    "note": "文字を取り出せませんでした（画像だけの PDF かもしれません）",
                }
            else:
                body = "\n\n".join(
                    f"--- {number} ページ ---\n{text}" for number, text in enumerate(pages, start=1)
                )
                heading = f"# {path.name}（{len(pages)} ページ。PDF から文字を取り出したもの）"
                self.text_path(path.name).write_text(f"{heading}\n\n{body}\n", encoding="utf-8")
                record["readable"] = True
                if empty:
                    record["note"] = (
                        f"{empty} ページは文字を取り出せませんでした"
                        "（図や画像だけのページかもしれません）"
                    )
        write_json_atomic(self.record_path(path.name), record)
        return record
