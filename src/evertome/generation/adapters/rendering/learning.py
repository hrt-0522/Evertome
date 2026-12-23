"""生成済みページを外部通信なしで操作し、画面の表示を宣言から独立に再計算する。"""

import json
import math
import sys
from pathlib import Path
from typing import Any

from playwright.sync_api import Error, Locator, Route, sync_playwright

from evertome.generation.domain.design import Practice
from evertome.generation.domain.series import LABELS, Series, displayed

ROOT = "https://lesson.invalid/"
CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'"


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def observe(root: Locator, s: Series, data: list[float]) -> dict[str, float]:
    dots = root.locator("svg circle")
    require(dots.count() == len(data) and dots.first.is_visible(), "数直線の点がない")
    xs = dots.evaluate_all("dots=>dots.map(d=>Number(d.getAttribute('cx')))")
    for x, value in zip(xs, data, strict=True):
        require(
            math.isclose(x, 16 + 288 * (value - s.low) / (s.high - s.low), abs_tol=1e-4),
            "点の位置が不一致",
        )
    seen = {}
    for key, expected in s.measure(data).items():
        out = root.locator(f'output [data-metric="{key}"]')
        require(out.is_visible(), f"{key} が非表示")
        unit = "個" if key == "count" else s.unit
        text = out.inner_text().split("（初期値との差")[0]
        require(
            text.startswith(LABELS[key] + " ") and text.endswith(unit),
            f"{key} の単位か表示名が不一致",
        )
        actual = float(text[len(LABELS[key]) + 1 : -len(unit)])
        require(
            actual == float(displayed(expected)),
            f"{key} 表示 {actual} と再計算 {expected} が不一致",
        )
        seen[key] = actual
    return seen


def exam(root: Locator, p: Practice, log: list[dict[str, Any]]) -> None:
    fields = root.locator("input")
    out = root.locator("output")
    for index, wrong in [(0, True), (0, False), (1, False)]:
        values = p.trials[index].values
        x = values[0]
        if p.mode == "boundary":
            fields.first.fill(str(x))
            answer = "往復" if x == 0.2 else "発散" if x > 0.2 else "収束"
            root.locator("select").select_option(
                ("発散" if answer != "発散" else "収束") if wrong else answer
            )
        else:
            if p.mode == "direction":
                y = values[1]
                a, b = 2 * x + y, x + 6 * y
                answers = [a, b, -a, -b]
            else:
                answers = [3 * x * x - 3]
            for i, v in enumerate(answers):
                fields.nth(i).fill(str(v + int(i == 0 and wrong)))
        require(not out.is_visible(), "予想前に解答が見える")
        root.locator(".actions button").first.click()
        require(
            out.is_visible() and out.inner_text().startswith("予想と一致しました") == (not wrong),
            "計算の正誤が不一致",
        )
        log.append(
            dict(
                action="wrong" if wrong else "transfer" if index else "retry",
                values=values,
                output=out.inner_text(),
            )
        )
        if not wrong and not index:
            root.locator(".actions button").last.click()


def exercise(root: Locator, p: Practice, log: list[dict[str, Any]]) -> None:
    if p.mode in ("derivative", "direction", "boundary"):
        exam(root, p, log)
        return
    s = p.series

    def record(action: str, data: list[float]) -> None:
        assert s is not None
        log.append(dict(action=action, data=data, observed=observe(root, s, data)))

    if s:
        record("initial", s.data)
        dot = root.locator("svg circle").first
        dot.scroll_into_view_if_needed()
        rect = dot.bounding_box()
        assert rect
        mouse = root.page.mouse
        mouse.move(rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2)
        mouse.down()
        end = s.high if s.data[0] == s.low else s.low
        mouse.move(319 if end == s.high else 1, rect["y"] + rect["height"] / 2, steps=3)
        mouse.up()
        record("drag", [end, *s.data[1:]])
        root.locator("header button").click()
        slider = root.locator("input[type=range]")
        value = s.high if s.data[0] != s.high else s.low
        slider.press("End" if value == s.high else "Home")
        moved = [value, *s.data[1:]]
        record("move", moved)
        root.locator(".new-value").fill(str(s.low))
        root.locator(".add").click()
        record("add", [*moved, s.low])
        root.locator(".remove").click()
        record("remove", moved)
        for key in s.metrics:
            root.locator("select").select_option(key)
            require(bool(root.locator(".reason").inner_text()), "観測の説明がない")
        root.locator("header button").click()
        record("reset", s.data)
    for i, wrong in [(0, True), (0, False), (1, False)]:
        trial = p.trials[i]
        choice = (trial.correct + int(wrong)) % len(trial.options)
        buttons = root.locator(".choices button" if s else ".predict .actions button")
        require(
            trial.question in root.inner_text() and trial.why not in root.inner_text(),
            "予想前の表示を確認",
        )
        buttons.nth(choice).click()
        if not s:
            root.get_by_role("button", name="この条件で試す").click()
        feedback = root.locator(".feedback").inner_text()
        require(trial.why in feedback and ("予想どおり" in feedback) != wrong, "正誤か理由が不一致")
        action = "wrong" if wrong else ("transfer" if i else "retry")
        if s:
            record(action, s.changed(trial.values))
            require(not wrong or p.misconception in feedback, "誤答の説明がない")
        else:
            require(
                trial.result in feedback and root.locator(".graph").is_visible(), "結果の表示がない"
            )
            if p.mode != "compare":
                values = root.locator('.knobs input[type="range"]').evaluate_all(
                    "els=>els.map(e=>e.valueAsNumber)"
                )
                require(values == trial.values, "操作値が不一致")
            log.append(
                dict(
                    action=action,
                    result=trial.result,
                    output=root.locator("output").inner_text(),
                    values=trial.values,
                )
            )
        require(root.evaluate("el=>el.scrollWidth<=el.clientWidth+2"), "教材が狭幅ではみ出す")
        if i == 0:
            root.get_by_role(
                "button", name="やり直す" if wrong else "別の条件へ", exact=True
            ).click()


def probe(job: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    observations = {}
    url = ROOT + "chapters/" + Path(job["page"]).name
    files = {
        ROOT + "assets/" + name: Path(job["assets"]) / name
        for name in ("series.js", "series.css", "inline.js", "inline.css", "book.css")
    }

    def route(request: Route) -> None:
        target = request.request.url
        if target == url:
            request.fulfill(path=job["page"], headers={"Content-Security-Policy": CSP})
        elif target in files and files[target].is_file():
            request.fulfill(path=files[target])
        else:
            request.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        static = browser.new_page(java_script_enabled=False, service_workers="block")
        static.set_default_timeout(2000)
        static.route("**/*", route)
        static.goto(url, wait_until="domcontentloaded")
        page = browser.new_page(
            viewport={"width": 320, "height": 800}, service_workers="block", reduced_motion="reduce"
        )
        page.set_default_timeout(2400)
        page.route("**/*", route)
        page.on("pageerror", lambda _: errors.append("教材スクリプトの実行エラー"))
        page.goto(url, wait_until="domcontentloaded")
        for case in job["cases"]:
            key = case["id"]
            root = page.locator("#" + key)
            observations[key] = []
            try:
                practice = Practice.model_validate(case["practice"])
                fallback = static.locator("#" + key)
                require(fallback.is_visible(), "JS 無効時の説明がない")
                for i, t in enumerate(practice.trials):
                    box = fallback.locator("details").nth(i)
                    require(not box.locator("p").is_visible(), "予想前に正答が見える")
                    box.locator("summary").click()
                    require(t.why in box.inner_text(), "JS 無効時の理由がない")
                observations[key].append(dict(action="static"))
                exercise(root, practice, observations[key])
            except Error:
                errors.append(f"{key} 操作不能。要素・読み込み・配置を確認")
            except ValueError as exc:
                errors.append(f"{key} {exc}")
        browser.close()
    return dict(engine="chromium", width=320, observations=observations, errors=errors)


if __name__ == "__main__":
    print(json.dumps(probe(json.load(sys.stdin))))
