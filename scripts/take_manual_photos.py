"""使い方（src/evertome/manual/）と README の写真を、作り物の本で撮り直す（#486）。

チュートリアル（manual/getting-started/tutorial.md）の手順を、そのまま画面で通しながら撮る。
写すのは、このスクリプトが一時のフォルダに作る作り物の本だけ（あなたの本や、手元のフォルダの場所は写らない）。
通せなかったら止まるので、チュートリアルの手順が今の画面で通るかの確かめにもなる。

画面を変えたら、これを動かして、変わった写真をまとめてコミットする。

使い方：
    cd clients/web && npm ci && npm run build && cd ..   # 画面をビルドしてから
    uv run python scripts/take_manual_photos.py
    （Chromium がなければ先に uv run playwright install chromium）
"""

import argparse
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

REPOSITORY = Path(__file__).resolve().parents[1]
PHOTOS = REPOSITORY / "src" / "evertome" / "manual" / "images"
WIDTH, HEIGHT = 1440, 900
LOOP_TIMEOUT_MS = 6 * 60_000
# 章のページの Draft タブは本の CSS と図が読み込まれない（#489）ので、直るまで撮らない

# 要件定義の作り物のセッション（application/phases/requirements/simulated.py）の質問への答え
THEME = "DevOps を始めるエンジニア向けの入門書"
CHOICES = (
    ("現場のエンジニア",),
    ("エージェントのループを自分で組める", "評価を作って品質を測れる"),
    ("エージェントのループ", "道具の呼び出し", "評価"),
    ("4 部 12 章",),
    ("です・ます",),
    ("公式ドキュメントを優先し、確認日を書く",),
    ("全章が検査に合格し、通しの確認が済んだら",),
)


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def start_server(books_dir: Path, port: int) -> subprocess.Popen:
    """作り物の本だけを置くフォルダで、画面のサーバーとワーカーを起こす。"""
    environment = {
        **os.environ,
        "EVERTOME_BOOKS_DIR": str(books_dir),
        "EVERTOME_SIMULATE_STEP_SECONDS": "0.2",
    }
    command = ["uv", "run", "evertome", "serve", "--port", str(port), "--with-worker"]
    server = subprocess.Popen(command, cwd=REPOSITORY, env=environment)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=2)
            return server
        except OSError:  # まだ起きていない
            time.sleep(0.5)
    server.terminate()
    raise SystemExit("サーバーが起きませんでした")


class Camera:
    def __init__(self, page: Page, folder: Path) -> None:
        self.page = page
        self.folder = folder
        self.taken: list[str] = []

    def shoot(self, name: str) -> None:
        self.page.wait_for_load_state("networkidle")
        time.sleep(0.4)  # 光る枠などの動きが落ち着くのを待つ
        self.page.screenshot(path=self.folder / f"{name}.png")
        self.taken.append(name)
        print(f"撮りました：{name}.png")


def control(page: Page, name: str, exact: bool = True):
    """名前の付いたボタンかリンク（画面ではどちらの作りもある）。"""
    return (
        page.get_by_role("button", name=name, exact=exact)
        .or_(page.get_by_role("link", name=name, exact=exact))
        .first
    )


def menu(page: Page, name: str) -> None:
    page.get_by_role("navigation").get_by_role("link", name=name, exact=True).first.click()


def counts_line(page: Page) -> str:
    """修正のページの件数の行（振り分け待ち・直す待ち・直し中・直した・見送り）。"""
    line = page.get_by_text("直すループの仕事", exact=True).first.locator("..")
    return line.inner_text().replace("\n", " ")


def fixed_count(page: Page) -> int:
    found = re.search(r"直した\s*(\d+)", counts_line(page))
    return int(found.group(1)) if found else 0


def walk_tutorial(page: Page, camera: Camera, url: str) -> None:
    # 手順 1：本を作る
    page.goto(f"{url}/books")
    control(page, "新しい本").wait_for()
    camera.shoot("books-empty")
    control(page, "新しい本").click()
    page.get_by_label("題（仮でよい。要件定義で変えられます）").fill("DevOps 入門")
    page.get_by_label("作り物で動かす").check()
    camera.shoot("new-book")
    page.get_by_role("button", name="作って要件定義へ").click()

    # 手順 2：要件定義で質問に答える
    page.wait_for_url("**/requirements")
    answer = page.get_by_placeholder("答えを書いてください", exact=False).first
    answer.wait_for()
    # 画面の準備ができる前に書いた文字は消える（Mac で起きた。#493）。残るまで書き直す
    deadline = time.monotonic() + 30
    while answer.input_value() != THEME:
        assert time.monotonic() < deadline, "要件定義の答えの欄に書き込めませんでした"
        answer.fill(THEME)
        time.sleep(0.5)
    page.get_by_role("button", name="答える").click()
    for number, picks in enumerate(CHOICES):
        page.get_by_role("button", name=picks[0], exact=True).last.wait_for()
        for pick in picks:
            page.get_by_role("button", name=pick, exact=True).last.click()
        if number == 2:
            camera.shoot("requirements-question")
        page.get_by_role("button", name="答える").click()
    page.get_by_text("検査を通りました").wait_for()
    camera.shoot("requirements-done")

    # 手順 3：「作る」を押す
    page.get_by_role("button", name="作る", exact=True).click()
    control(page, "概要を見る →").click()

    # 手順 4：概要で進み具合を見る
    page.get_by_text("今ここ").first.wait_for(timeout=60_000)
    camera.shoot("overview-running")
    # フェーズの帯で仕上げが済みになるまで（#513。詳しい図はたたんである）
    expect(page.locator("[data-phase=finish][data-state=done]").first).to_be_visible(
        timeout=LOOP_TIMEOUT_MS
    )
    expect(page.get_by_text("ループは止まっています").first).to_be_visible(timeout=60_000)
    camera.shoot("overview")

    # 手順 5：設計書と章を読む
    menu(page, "Design docs")
    page.get_by_text("目次").first.wait_for()
    camera.shoot("design-docs")
    menu(page, "Chapters")
    page.get_by_role("table").first.wait_for()
    camera.shoot("chapters")
    page.get_by_role("table").first.get_by_role("link").first.click()
    control(page, "Draft", exact=False).wait_for()
    control(page, "Attempts", exact=False).click()
    camera.shoot("chapter-attempts")

    # 手順 6：エージェントが何をしたかを見る
    menu(page, "Runs")
    page.get_by_role("table").first.wait_for()
    camera.shoot("runs")
    page.get_by_role("table").first.get_by_role("link").first.click()
    page.get_by_role("main").get_by_role("link", name="Overview", exact=True).wait_for()
    camera.shoot("run-overview")
    page.get_by_role("main").get_by_role("link", name="Trace", exact=True).click()
    page.get_by_text("スパン", exact=False).first.wait_for()
    camera.shoot("run-trace")

    # 手順 7：仕上げの報告を読む
    menu(page, "Polish")
    page.get_by_text("仕上げエージェントが直したこと").first.wait_for()
    camera.shoot("polish")

    # 手順 8：書けた本を読む
    menu(page, "Artifacts")
    control(page, "目次を開く").wait_for()
    camera.shoot("artifacts")

    # 手順 9：直したいところを伝える
    menu(page, "Revisions")
    page.get_by_role("button", name="修正項目を足す").click()
    page.locator('[data-page="ch01"]').click()
    page.get_by_placeholder("何が問題か", exact=False).fill("1.1 の説明が短い")
    camera.shoot("revision-add")
    fixed_before = fixed_count(page)
    page.get_by_role("button", name="足す", exact=True).click()
    deadline = time.monotonic() + LOOP_TIMEOUT_MS / 1000
    while fixed_count(page) <= fixed_before or "直し中 0" not in counts_line(page):
        assert time.monotonic() < deadline, "足した修正項目が直りませんでした"
        time.sleep(1)
    camera.shoot("revisions")
    page.get_by_role("button", name="Chat", exact=True).click()
    camera.shoot("chat")
    page.get_by_role("button", name="閉じる").click()

    # 手順 10：変わったところを確かめる
    menu(page, "Changelog")
    page.get_by_role("list").first.wait_for()
    camera.shoot("changelog")

    # 全体のようす：Console Home（#515）と、基盤のトップの例（#511）
    page.goto(f"{url}/")
    page.get_by_role("heading", name="Console Home").wait_for()
    camera.shoot("console-home")
    menu(page, "Observability")
    page.get_by_role("heading", name="Observability").wait_for()
    camera.shoot("platform-observability")


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").strip().splitlines()[0])
    parser.add_argument("--out", type=Path, default=PHOTOS, help="写真を書き出すフォルダ")
    parser.add_argument("--chromium", help="Chromium の場所（Playwright のものを使わないとき）")
    arguments = parser.parse_args()
    arguments.out.mkdir(parents=True, exist_ok=True)
    port = free_port()
    folder = tempfile.TemporaryDirectory(prefix="evertome-tutorial-", ignore_cleanup_errors=True)
    with folder as temporary:
        server = start_server(Path(temporary) / "books", port)
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=arguments.chromium)
                page = browser.new_page(locale="ja-JP", viewport={"width": WIDTH, "height": HEIGHT})
                camera = Camera(page, arguments.out)
                try:
                    walk_tutorial(page, camera, f"http://127.0.0.1:{port}")
                except Exception:
                    failed = Path(tempfile.gettempdir()) / "manual-photos-failed.png"
                    page.screenshot(path=failed, full_page=True)
                    print(f"通せませんでした。止まったときの画面：{failed}")
                    raise
                browser.close()
        finally:
            server.terminate()
            server.wait(20)
    print(f"{len(camera.taken)} 枚を {arguments.out} に書きました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
