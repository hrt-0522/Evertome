"""要件定義の資料：人が画面から置くファイル（試験ガイドの PDF など。#71）。

置き場は <本>/requirements/resources/。種類は限定しない。エージェントが読めるかは種類で決まる。
- pdf：プログラムが文字に起こし、requirements/extracted/<名前>.txt を読ませる
- text：Markdown・テキスト・HTML など、文字のファイル。そのまま読ませる
- image：PNG・JPEG・GIF・WebP。エージェントは画像として読める
- other：それ以外（Word・Excel など）。置けるが、エージェントは中身を読めないかもしれない
"""

import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Literal

ResourceKind = Literal["pdf", "text", "image", "other"]


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


MAX_NAME_LENGTH = 200


SNIFF_BYTES = 8192  # 文字のファイルかを見る、頭の長さ


KIND_LABELS: dict[ResourceKind, str] = {
    "pdf": "PDF",
    "text": "テキスト",
    "image": "画像",
    "other": "そのほか",
}


OTHER_NOTE = "エージェントが中身を読めない形式です。PDF・テキスト・画像なら読めます"


def check_resource_name(name: str) -> str:
    """ファイルの名前だけにして（フォルダは捨てる）、置ける名前か確かめる。だめなら ValueError。"""
    plain = unicodedata.normalize("NFC", re.split(r"[\\/]", name)[-1]).strip()
    if not plain or plain in (".", ".."):
        raise ValueError("ファイルの名前がありません")
    if plain.startswith("."):
        raise ValueError("「.」で始まる名前のファイルは置けません")
    if any(unicodedata.category(character) == "Cc" for character in plain):
        raise ValueError("ファイルの名前に制御文字があります")
    if len(plain) > MAX_NAME_LENGTH:
        raise ValueError(f"ファイルの名前が長すぎます（{MAX_NAME_LENGTH} 文字まで）")
    return plain


def suffix_of(name: str) -> str:
    return "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""


def resource_kind(name: str, head: bytes) -> ResourceKind:
    """拡張子と、ファイルの頭のバイトから種類を決める。"""
    suffix = suffix_of(name)
    if suffix == ".pdf" or head.startswith(b"%PDF-"):
        return "pdf"
    if suffix in IMAGE_SUFFIXES:
        return "image"
    sample = head[:SNIFF_BYTES]
    if b"\x00" in sample:
        return "other"
    try:
        sample.decode("utf-8")
    except UnicodeDecodeError as error:
        # 頭の長さで切ったせいで、最後の文字が途中で切れただけなら文字のファイル
        if error.start < len(sample) - 3:
            return "other"
    return "text"


@dataclass(frozen=True)
class Resource:
    """置かれた資料 1 つと、エージェントが読めるか。"""

    name: str
    size: int  # バイト
    kind: ResourceKind
    readable: bool
    read_path: str | None  # エージェントが読む場所（requirements/ からの相対）。読めなければ None
    pages: int | None = None  # PDF のページ数
    empty_pages: int = 0  # PDF で、文字を取り出せなかったページの数
    note: str = ""  # 読めない理由や、気をつけること

    def summary(self) -> str:
        """会話と画面に出す、短い説明（「PDF・15 ページを文字に起こしました」など）。"""
        if self.kind == "pdf" and self.readable:
            text = f"PDF・{self.pages} ページを文字に起こしました"
        elif self.readable:
            text = f"{KIND_LABELS[self.kind]}としてそのまま読めます"
        else:
            text = f"{KIND_LABELS[self.kind]}・読めません"
        return f"{text}（{self.note}）" if self.note else text

    def agent_line(self) -> str:
        """エージェントに渡す、資料の一覧の 1 行。"""
        if self.readable:
            return f"- {self.name}（{self.summary()}）：Read で読む場所 {self.read_path}"
        return f"- {self.name}（{self.summary()}）：中身を読めない。読んだことにしない"

    def to_json(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "size": self.size,
            "kind": self.kind,
            "kind_label": KIND_LABELS[self.kind],
            "readable": self.readable,
            "read_path": self.read_path,
            "pages": self.pages,
            "empty_pages": self.empty_pages,
            "note": self.note,
            "summary": self.summary(),
        }
