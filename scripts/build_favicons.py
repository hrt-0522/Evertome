"""画面のファビコンを、元の絵（SVG）から作る（#413）。

clients/web/src/assets/icons/icon.svg を Chromium（Playwright）で描き、同じフォルダに書き出す：
- favicon.ico：16・32・48 の PNG を 1 つにまとめたもの（SVG を読めないブラウザ向け）
- apple-touch-icon.png：180×180。角丸にしない（iPhone・iPad が自分で丸める）

手で描いた画像は置かない。絵を変えたら、これを動かして 3 つまとめてコミットする。

使い方：uv run python scripts/build_favicons.py
"""

import re
import struct
from pathlib import Path

from playwright.sync_api import sync_playwright

ICONS = Path(__file__).resolve().parents[1] / "clients" / "web" / "src" / "assets" / "icons"
SOURCE = ICONS / "icon.svg"
ICO_SIZES = (16, 32, 48)
TOUCH_SIZE = 180


def square_corners(svg: str) -> str:
    """地の角丸（最初の rect の rx）を外す。"""
    return re.sub(r'(<rect [^>]*?) rx="[^"]+"', r"\1", svg, count=1)


def render(svg: str, size: int, page) -> bytes:
    sized = svg.replace("<svg ", f'<svg width="{size}" height="{size}" ', 1)
    page.set_viewport_size({"width": size, "height": size})
    page.set_content(f'<body style="margin:0;background:transparent">{sized}</body>')
    return page.screenshot(omit_background=True)


def ico(pngs: dict[int, bytes]) -> bytes:
    """PNG をそのまま入れた ICO（Windows Vista 以降と今のブラウザが読む形）。"""
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = len(header) + 16 * len(pngs)
    entries = b""
    for size, data in pngs.items():
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    return header + entries + b"".join(pngs.values())


def main() -> None:
    svg = SOURCE.read_text(encoding="utf-8")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(device_scale_factor=1)
        pngs = {size: render(svg, size, page) for size in ICO_SIZES}
        touch = render(square_corners(svg), TOUCH_SIZE, page)
        browser.close()
    (ICONS / "favicon.ico").write_bytes(ico(pngs))
    (ICONS / "apple-touch-icon.png").write_bytes(touch)
    print(f"書き出した：{ICONS / 'favicon.ico'}、{ICONS / 'apple-touch-icon.png'}")


if __name__ == "__main__":
    main()
