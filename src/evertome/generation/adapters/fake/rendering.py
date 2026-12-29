"""作り物の書き出し：CSS と図の PNG を作ったことにする（利用枠も Chromium も使わない）。"""

import struct
import zlib
from pathlib import Path
from typing import Any

from evertome.generation.domain.layout import BookPaths, figure_png


def blank_png() -> bytes:
    """1×1 の白い PNG（作り物の図）。"""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    pixels = zlib.compress(b"\x00\xff\xff\xff")
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")
    )


class SimulatedRenderer:
    """作り物の本：CSS と PNG を作ったことにする。"""

    def probe_learning(
        self, paths: BookPaths, chapter: str, cases: list[dict[str, Any]]
    ) -> dict[str, Any]:
        return dict(engine="substitute", errors=["代役のため操作は未実測"])

    def probe_stages(
        self, paths: BookPaths, chapter: str, cases: list[dict[str, Any]], pictures: Path | None
    ) -> list[str]:
        return []

    def verify_programs(self, worker: str, examples: list[dict[str, Any]]) -> list[str]:
        return []

    def run_versions(
        self, versions: list[str], policy: str, examples: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        return []

    def build_stylesheet(self, paths: BookPaths) -> list[str]:
        target = paths.stylesheet_path
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_text("/* 作り物の本の CSS */\n", encoding="utf-8")
        return []

    def render_figures(self, paths: BookPaths, sources: list[Path]) -> list[str]:
        paths.images_dir.mkdir(parents=True, exist_ok=True)
        for source in sources:
            figure_png(paths, source).write_bytes(blank_png())
        return []
