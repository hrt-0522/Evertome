"""本文の差分の規則（#239、ADR 0063）：章の原稿を読むまとまりに分け、まとまりごとに比べる。

読む人が「何が変わったか」を追えるよう、HTML の行ではなく、見出し・段落・箇条・コード・図の説明を
1 つのまとまりにして比べる。図の中の字（svg）・数式の中身・script・style は比べない。
I/O はしない（読むのは application/change_log.py）。
"""

import difflib
from html.parser import HTMLParser
from typing import Any, Literal

ChangeKind = Literal["same", "added", "removed", "skipped"]

# 1 つのまとまりになる要素
BLOCK_TAGS = frozenset(
    {"h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre", "figcaption", "blockquote", "dt", "dd"}
    | {"td", "th", "caption"}
)
# 中の字を比べない要素
SKIPPED_TAGS = frozenset({"svg", "math", "script", "style"})
# 変わったまとまりの前後に残す、変わっていないまとまりの数
DEFAULT_CONTEXT = 2


class BlockParser(HTMLParser):
    """HTML を読むまとまりの字に分ける。まとまりの中のまとまり（li の中の p）は外側にまとめる。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[str] = []
        self.open_blocks: list[str] = []
        self.skipping = 0
        self.pieces: list[str] = []
        self.preformatted = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in SKIPPED_TAGS:
            self.skipping += 1
        elif tag in BLOCK_TAGS and not self.skipping:
            if not self.open_blocks:
                self.pieces = []
                self.preformatted = tag == "pre"
            self.open_blocks.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIPPED_TAGS:
            self.skipping = max(self.skipping - 1, 0)
        elif tag in BLOCK_TAGS and self.open_blocks and not self.skipping:
            self.open_blocks.pop()
            if not self.open_blocks:
                self.finish_block()

    def handle_data(self, data: str) -> None:
        if self.open_blocks and not self.skipping:
            self.pieces.append(data)

    def finish_block(self) -> None:
        raw = "".join(self.pieces)
        text = raw.strip("\n") if self.preformatted else " ".join(raw.split())
        if text.strip():
            self.blocks.append(text)
        self.pieces = []


def blocks_of(html: str) -> list[str]:
    """章の原稿を、読むまとまりの字の並びにする。コードは改行を残し、ほかは空白をまとめる。"""
    parser = BlockParser()
    parser.feed(html)
    parser.close()
    return parser.blocks


def block(kind: ChangeKind, text: str | None, count: int = 1) -> dict[str, Any]:
    return {"kind": kind, "text": text, "count": count}


def diff_blocks(
    old: list[str], new: list[str], context: int = DEFAULT_CONTEXT
) -> list[dict[str, Any]]:
    """まとまりの差分。変わったまとまりから context より離れた、変わっていないまとまりは
    「skipped」1 つ（count にその数）にまとめる。書き換えは removed のあとに added。"""
    result: list[dict[str, Any]] = []
    matcher = difflib.SequenceMatcher(a=old, b=new, autojunk=False)
    opcodes = matcher.get_opcodes()
    for index, (tag, old_start, old_end, new_start, new_end) in enumerate(opcodes):
        if tag == "equal":
            same = new[new_start:new_end]
            keep_before = context if index > 0 else 0
            keep_after = context if index < len(opcodes) - 1 else 0
            if len(same) <= keep_before + keep_after:
                result.extend(block("same", text) for text in same)
                continue
            result.extend(block("same", text) for text in same[:keep_before])
            result.append(block("skipped", None, len(same) - keep_before - keep_after))
            result.extend(block("same", text) for text in same[len(same) - keep_after :])
            continue
        result.extend(block("removed", text) for text in old[old_start:old_end])
        result.extend(block("added", text) for text in new[new_start:new_end])
    return result


def count_changes(blocks: list[dict[str, Any]]) -> tuple[int, int]:
    """差分の、足したまとまりと消したまとまりの数。"""
    added = sum(1 for item in blocks if item["kind"] == "added")
    removed = sum(1 for item in blocks if item["kind"] == "removed")
    return added, removed
