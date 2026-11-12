"""ページの CSS と図の PNG を作る（決まった手順なので、プログラムで行う）。

- CSS：Tailwind の単体の CLI（pytailwindcss が版を固定して入れる）で、theme/ から作る。
  書体（Noto Sans JP）も theme/ に同梱していて、CSS と一緒に site/assets/fonts/ に写す
- 図：figures/*.html を、ヘッドレスの Chromium（Playwright）で 1280×720 の PNG にする。
  ブラウザが固まってループが止まらないよう、別のプロセスで動かし、時間で打ち切る
- 作り物の本では、どちらも作り物にする（道具を入れずに流れを試せる）
"""

import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from textbook_creator.book.workspace import BookPaths
from textbook_creator.common.files import read_json

TAILWIND_VERSION = "v3.4.17"
THEME_DIR = Path(__file__).resolve().parent / "theme"
FIGURE_TIMEOUT_SECONDS = 120  # 1 枚あたり
STYLESHEET_TIMEOUT_SECONDS = 300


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


class Renderer(Protocol):
    def build_stylesheet(self, paths: BookPaths) -> list[str]: ...

    def render_figures(self, paths: BookPaths, sources: list[Path]) -> list[str]: ...


def figure_png(paths: BookPaths, source: Path) -> Path:
    return paths.images_dir / f"{source.stem}.png"


def stale_figures(paths: BookPaths, sources: list[Path]) -> list[Path]:
    """PNG がない、または HTML か CSS のほうが新しい図。"""
    stylesheet = paths.stylesheet_path
    stylesheet_time = stylesheet.stat().st_mtime if stylesheet.exists() else 0.0
    stale = []
    for source in sources:
        png = figure_png(paths, source)
        newest_input = max(source.stat().st_mtime, stylesheet_time)
        if not png.exists() or png.stat().st_mtime < newest_input:
            stale.append(source)
    return stale


def tailwind_config(paths: BookPaths) -> str:
    """テーマの設定に、この本の HTML の場所を足した設定（絶対パス）。"""
    content = [
        (paths.build_dir / "**" / "*.html").as_posix(),
        (paths.figures_dir / "**" / "*.html").as_posix(),
    ]
    theme = (THEME_DIR / "tailwind.config.js").as_posix()
    return (
        f"const theme = require({theme!r});\n"
        f"module.exports = {{ ...theme, content: {content!r} }};\n"
    )


@dataclass
class BrowserRenderer:
    figure_timeout_seconds: int = FIGURE_TIMEOUT_SECONDS

    def build_stylesheet(self, paths: BookPaths) -> list[str]:
        import pytailwindcss

        paths.stylesheet_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / "tailwind.config.js"
            config.write_text(tailwind_config(paths), encoding="utf-8")
            built = Path(temporary) / "book.css"
            try:
                pytailwindcss.run(
                    ["-c", str(config), "-i", str(THEME_DIR / "input.css"), "-o", str(built)]
                    + ["--minify"],
                    cwd=str(paths.root),
                    auto_install=True,
                    version=TAILWIND_VERSION,
                )
            except subprocess.CalledProcessError as error:
                output = (error.stderr or error.output or b"").decode("utf-8", "replace")
                return [f"CSS を作れなかった：{output.strip()[-300:]}"]
            replace_if_changed(built, paths.stylesheet_path)
        copy_fonts(paths)
        return []

    def render_figures(self, paths: BookPaths, sources: list[Path]) -> list[str]:
        if not sources:
            return []
        paths.images_dir.mkdir(parents=True, exist_ok=True)
        command = [
            sys.executable,
            "-m",
            "textbook_creator.book.write.screenshot",
            "--output-dir",
            str(paths.images_dir),
            "--timeout",
            str(self.figure_timeout_seconds),
            *map(str, sources),
        ]
        # ブラウザを入れる時間（初回だけ）と、1 枚ごとの時間を足した分で打ち切る
        limit = 600 + self.figure_timeout_seconds * len(sources)
        try:
            completed = subprocess.run(command, capture_output=True, text=True, timeout=limit)
        except subprocess.TimeoutExpired:
            return [f"図の書き出しが {limit} 秒で終わらなかった"]
        return [line for line in completed.stdout.splitlines() if line.strip()] + (
            [f"図の書き出しが失敗した：{completed.stderr.strip()[-300:]}"]
            if completed.returncode not in (0, 1)
            else []
        )


class SimulatedRenderer:
    """作り物の本：CSS と PNG を作ったことにする。"""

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


def replace_if_changed(built: Path, target: Path) -> None:
    """中身が変わったときだけ置き換える（変わらない CSS で図を作り直さないため）。"""
    content = built.read_bytes()
    if target.exists() and target.read_bytes() == content:
        return
    target.write_bytes(content)


def copy_fonts(paths: BookPaths) -> None:
    """テーマの書体を site/assets/fonts/ に写す（book.css が読む場所。足りないものだけ）。"""
    target_dir = paths.stylesheet_path.parent / "fonts"
    for source in sorted((THEME_DIR / "fonts").rglob("*")):
        if not source.is_file():
            continue
        target = target_dir / source.relative_to(THEME_DIR / "fonts")
        if target.exists() and target.stat().st_size == source.stat().st_size:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def renderer_for(paths: BookPaths) -> Renderer:
    meta = read_json(paths.meta_path) or {}
    return SimulatedRenderer() if meta.get("simulate") else BrowserRenderer()
