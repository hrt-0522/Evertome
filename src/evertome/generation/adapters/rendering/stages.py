"""組み上がったページの動く図を、読者と同じように動かして確かめる。

設計の手順から作り直したコマと、画面に出た説明・値・並びを照らす。大きさや重なりの誤りは設計の
担当へ、表示の誤りは組み立ての担当へ返す。
"""

import json
import sys
from pathlib import Path
from typing import Any

from playwright.sync_api import Error, Locator, Page, Route, sync_playwright

ROOT = "https://lesson.invalid/"
CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'"
WIDTHS = (320, 900)

# 1 コマずつ進め、読者に見える文字と、はみ出し・重なりを集める
WALK = """(root, count) => {
  const next = root.querySelector('.stage-next');
  const frames = [];
  const crowded = new Set();
  for (let i = 0; i < count; i++) {
    if (i) next.click();
    for (const picture of root.querySelectorAll('.stage-view svg[role=img]')) {
      const box = picture.viewBox.baseVal;
      const place = new Map();
      for (const text of picture.querySelectorAll('text')) {
        const b = text.getBBox();
        const own = text.closest('.item');
        const move = own ? new DOMMatrix(getComputedStyle(own).transform) : {e: 0, f: 0};
        const r = {x: b.x + move.e, y: b.y + move.f, w: b.width, h: b.height,
          text: text.textContent};
        if (r.x < box.x - 1 || r.x + r.w > box.x + box.width + 1 ||
            r.y < box.y - 2 || r.y + r.h > box.y + box.height + 2)
          crowded.add('端で切れる文字「' + r.text + '」');
        for (const o of place.values()) {
          const w = Math.min(r.x + r.w, o.x + o.w) - Math.max(r.x, o.x);
          const h = Math.min(r.y + r.h, o.y + o.h) - Math.max(r.y, o.y);
          if (w > 3 && h > 5) crowded.add('重なる文字「' + o.text + '」「' + r.text + '」');
        }
        place.set(text, r);
      }
    }
    frames.push({
      note: root.querySelector('.stage-note').textContent,
      values: Array.from(root.querySelectorAll('.stage-values > div'), d =>
        [d.children[0].textContent, d.children[1].textContent]),
      views: Array.from(root.querySelectorAll('.stage-view'), v => ({
        label: v.querySelector('.stage-name').textContent,
        items: Array.from(v.querySelectorAll('.front .item text'), t =>
          [t.closest('.item').style.transform, t.textContent]),
        cells: Array.from(v.querySelectorAll('tbody td'), t => t.textContent),
        lines: v.querySelectorAll('.front .line').length,
      })),
    });
  }
  return {frames, crowded: Array.from(crowded).slice(0, 4),
    wide: root.scrollWidth > root.clientWidth + 2, ended: count === 1 || next.disabled};
}"""


def same(view: dict[str, Any], seen: dict[str, Any]) -> bool:
    if seen["label"] != view["label"]:
        return False
    if view["kind"] == "row":
        # 要素は使い回すので、置かれた位置の順に読む
        ordered = sorted(
            seen["items"], key=lambda item: float(item[0].split("(")[1].split("px")[0])
        )
        return [text for _, text in ordered] == view["items"]
    if view["kind"] == "net":
        return sorted(text for _, text in seen["items"]) == sorted(n[1] for n in view["nodes"])
    if view["kind"] == "table":
        return seen["cells"] == [cell for line in view["rows"] for cell in line]
    return seen["lines"] == len(view["lines"])


def choose(root: Locator, case: dict[str, Any], places: list[int]) -> None:
    for control, place in zip(case["controls"], places, strict=True):
        knob = root.locator(f'[data-control="{control["name"]}"]')
        if control["numeric"]:
            knob.fill(str(place))
        else:
            knob.select_option(str(place))


def settings_to_try(case: dict[str, Any]) -> list[list[int]]:
    """最初の値と、つまみごとの両端。全部の組み合わせのコマは設計の検査で計算済み。"""
    start = [c["start"] for c in case["controls"]]
    tried = [start]
    for i, control in enumerate(case["controls"]):
        for end in (0, len(control["values"]) - 1):
            places = [*start[:i], end, *start[i + 1 :]]
            if places not in tried:
                tried.append(places)
    return tried


def walk(page: Page, case: dict[str, Any], width: int, pictures: Path | None) -> list[str]:
    root = page.locator("#" + case["id"])
    if root.count() != 1 or "stage-ready" not in (root.get_attribute("class") or ""):
        return ["【組立】動く図が表示されない"]
    problems = []
    for places in settings_to_try(case):
        choose(root, case, places)
        position = 0
        for control, place in zip(case["controls"], places, strict=True):
            position = position * len(control["values"]) + place
        run = case["runs"][position]
        seen = root.evaluate(WALK, len(run))
        for frame, got in zip(run, seen["frames"], strict=True):
            if (
                got["note"] != frame["note"]
                or got["values"] != frame["values"]
                or len(got["views"]) != len(frame["views"])
                or not all(map(same, frame["views"], got["views"]))
            ):
                problems.append(f"【組立】動く図の表示が計算したコマと違う：{frame['note']}")
                break
        if not seen["ended"]:
            problems.append("【組立】動く図が最後のコマで止まらない")
        if seen["wide"]:
            problems.append(f"【組立】動く図が幅 {width} の画面からはみ出す")
        problems += [f"【設計】動く図の{item}。文字か数を減らす" for item in seen["crowded"]]
    if pictures:
        photograph(root, case, pictures)
    return problems


def photograph(root: Locator, case: dict[str, Any], pictures: Path) -> None:
    """検査役が見る画像。最初の設定の、はじめ・途中・終わり。"""
    pictures.mkdir(parents=True, exist_ok=True)
    start = [c["start"] for c in case["controls"]]
    choose(root, case, start)
    position = 0
    for control, place in zip(case["controls"], start, strict=True):
        position = position * len(control["values"]) + place
    last = len(case["runs"][position]) - 1
    for index in sorted({0, last // 3, last * 2 // 3, last}):
        if last:
            root.locator(".stage-seek").fill(str(index))
        root.screenshot(path=str(pictures / f"{case['id']}-{index + 1:03d}.png"))


def probe(job: dict[str, Any]) -> list[str]:
    url = ROOT + "chapters/" + Path(job["page"]).name
    assets = Path(job["assets"])
    pictures = Path(job["pictures"]) if job["pictures"] else None
    problems: list[str] = []

    def route(request: Route) -> None:
        target = request.request.url
        name = target.removeprefix(ROOT + "assets/")
        file = (assets / name).resolve()
        if target == url:
            request.fulfill(path=job["page"], headers={"Content-Security-Policy": CSP})
        elif name != target and file.is_relative_to(assets.resolve()) and file.is_file():
            request.fulfill(path=file)
        else:
            request.abort()

    def failed(_: Error) -> None:
        problems.append("【組立】動く図のスクリプトの誤り")

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width in WIDTHS:
            page = browser.new_page(
                viewport={"width": width, "height": 900},
                service_workers="block",
                reduced_motion="reduce",
            )
            page.set_default_timeout(5000)
            page.route("**/*", route)
            page.on("pageerror", failed)
            page.goto(url, wait_until="load")
            for case in job["cases"]:
                try:
                    found = walk(page, case, width, pictures if width == WIDTHS[-1] else None)
                except Error:
                    found = ["【組立】動く図を操作できない"]
                # 担当の印を先頭に保つ（review_returns.owner が先頭を見る）
                problems += [f"{text}（{case['id']}）" for text in found]
            page.close()
        browser.close()
    return list(dict.fromkeys(problems))


if __name__ == "__main__":
    print(json.dumps(probe(json.load(sys.stdin))))
