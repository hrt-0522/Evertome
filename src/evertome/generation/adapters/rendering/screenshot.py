"""図の HTML を PNG にする（render.py が別のプロセスとして呼ぶ）。

python -m evertome.generation.adapters.rendering.screenshot \
    --output-dir DIR [--timeout 秒] 図.html ...

1 枚ごとに時間で打ち切る。うまくいかなかった図は 1 行ずつ標準出力に書き、終了コード 1 で終わる。
Chromium が入っていなければ、最初に入れる（playwright install chromium）。
"""

import argparse
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.sync_api import Page, Route

WIDTH, HEIGHT, SCALE = 1280, 720, 2


def ensure_browser() -> None:
    subprocess.run(
        [sys.executable, "-m", "playwright", "install", "chromium"],
        check=True,
        capture_output=True,
    )


def offline_figure(page: "Page", source: Path, assets: Path) -> None:
    # ファイル名を要求から組み立てず、生成済みの CSS と同梱書体だけを返す。
    origin = "https://figure.invalid/"
    allowed = {origin + "site/assets/book.css": assets / "book.css"}
    for font in (assets / "fonts").rglob("*.woff2"):
        if font.resolve().is_relative_to(assets.resolve()):
            allowed[origin + "site/assets/" + font.relative_to(assets).as_posix()] = font

    def respond(route: "Route") -> None:
        url = route.request.url
        if url == origin + "figures/page.html":
            route.fulfill(
                content_type="text/html; charset=utf-8",
                body=source.read_bytes(),
                headers={
                    "Content-Security-Policy": (
                        "default-src 'none'; style-src 'self' 'unsafe-inline'; font-src 'self'"
                    )
                },
            )
        elif url in allowed and allowed[url].is_file():
            route.fulfill(path=allowed[url])
        else:
            route.abort()

    page.context.route("**/*", respond)
    page.goto(origin + "figures/page.html")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("sources", nargs="+", type=Path)
    parser.add_argument("--offline", action="store_true")
    arguments = parser.parse_args(argv)

    from playwright.sync_api import Error, sync_playwright

    problems: list[str] = []
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Error:
            if arguments.offline:
                raise
            ensure_browser()
            browser = playwright.chromium.launch()
        for source in arguments.sources:
            output = arguments.output_dir / f"{source.stem}.png"
            page = browser.new_page(
                viewport={"width": WIDTH, "height": HEIGHT},
                device_scale_factor=SCALE,
                offline=arguments.offline,
                java_script_enabled=not arguments.offline,
                service_workers="block" if arguments.offline else "allow",
            )
            try:
                if arguments.offline:
                    offline_figure(page, source, arguments.output_dir.parent / "assets")
                else:
                    page.goto(source.resolve().as_uri(), timeout=arguments.timeout * 1000)
                page.wait_for_load_state("networkidle", timeout=arguments.timeout * 1000)
                page.evaluate("document.fonts.ready.then(() => true)")  # 書体を読み終えてから撮る
                page.screenshot(path=str(output), timeout=arguments.timeout * 1000)
            except Error as error:
                problems.append(f"図 {source.name} を PNG にできなかった：{str(error)[:200]}")
            finally:
                page.close()
        browser.close()
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
