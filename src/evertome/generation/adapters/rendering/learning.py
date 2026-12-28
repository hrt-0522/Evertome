"""生成済みページを外部通信なしで操作し、画面の表示を宣言から独立に再計算する。"""

import json
import re
import sys
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from playwright.sync_api import Error, Locator, Route, sync_playwright

from evertome.generation.domain.design import (
    Diagram,
    Practice,
    diagram_instruction,
    instruction,
    supplement,
)
from evertome.generation.domain.line_contract import KEYS, RGB, wrong_mark
from evertome.generation.domain.series import (
    LABELS,
    MARKS,
    NumberLine,
    Series,
    displayed,
    missing_line,
)

ROOT = "https://lesson.invalid/"
CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'"


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def check_line(plot: Locator, s: NumberLine, data: list[float], *, initial: bool = False) -> None:
    """同じ数値欄を残して線だけ壊れた場合も、実際の座標・形・可視性で検出する。"""
    require(plot.count() == 1 and plot.is_visible(), "【組立】数直線がないか重複")
    measured = s.measure(data)
    keys = [k for k in s.metrics if k in MARKS]
    disclosure = plot.locator("details")
    if initial and keys:
        require(
            disclosure.count() == 1 and not plot.locator(".line-key").is_visible(),
            "【組立】初期値の印の先出し",
        )
        disclosure.locator("summary").press("Enter")
    state = plot.evaluate("""figure=>{
        const axis=figure.querySelector('.line-axis');
        const visible=e=>{
            const b=e.getBoundingClientRect(), c=getComputedStyle(e);
            return e.checkVisibility({opacityProperty:true,visibilityProperty:true}) &&
              b.width>0 && b.height>0 && b.left>=-1 && b.right<=innerWidth+1 &&
              c.fill!=='none' && c.fill!=='transparent' &&
              !(c.fill.startsWith('rgba(') && c.fill.endsWith(', 0)')) &&
              Number(c.fillOpacity)>0;
        };
        const all=q=>Array.from(figure.querySelectorAll(q));
        const shape=e=>{
            const r=e.getBoundingClientRect();
            const a=axis.getBoundingClientRect();
            const b=e.ownerSVGElement.getBoundingClientRect();
            return {visible:visible(e),x:320*(r.x+r.width/2-a.x)/a.width,
                y:320*(r.y+r.height/2-b.y)/b.width,
                fill:getComputedStyle(e).fill,name:e.dataset.mark,shape:e.getAttribute('d'),size:Math.min(r.width,r.height)};
        };
        return !axis?{}:{
          baseline:all('.line-axis path').some(e=>{
              const c=getComputedStyle(e);
              return e.getAttribute('d')==='M16 0H304M16 -5v10M304 -5v10' &&
                e.checkVisibility({opacityProperty:true,visibilityProperty:true}) &&
                c.stroke!=='none' && parseFloat(c.strokeWidth)>0 && Number(c.strokeOpacity)>0;
          }),
          description:axis.getAttribute('aria-label'),
          axis:all('.line-axis text').map(e=>visible(e)?e.textContent:null),
          dots:all('.line-axis circle').map(shape),
          marks:all('[data-mark]').map(shape),
          labels:all('[data-legend]').map(e=>visible(e)?[e.dataset.legend,e.innerText,getComputedStyle(e).color]:null)
        };
    }""")
    require(
        state.get("baseline") is True
        and state.get("axis") == [decimal_label(s.low), decimal_label(s.high)],
        "【組立】数直線の目盛りが不一致",
    )

    def placed(info: dict[str, Any], value: float) -> bool:
        return (
            info["visible"]
            and info["size"] >= 5
            and abs(info["x"] - (16 + 288 * (value - s.low) / (s.high - s.low))) < 0.1
        )

    label = f"{s.label}の数直線（{s.unit}）"
    values = "、".join(map(decimal_label, data))
    require(
        state["description"]
        in (label + values, label + "。" + values + "。下のボタンとスライダーで変更できます。"),
        "【組立】数直線の読み上げと値が不一致",
    )
    dots = state["dots"]
    require(
        len(dots) == len(data)
        and all(
            abs(d["x"] - prev["x"]) > 12 or abs(d["y"] - prev["y"]) > 12
            for i, d in enumerate(dots)
            for prev in dots[:i]
        )
        and all(placed(d, n) for d, n in zip(dots, data, strict=True)),
        "【組立】数直線の点の位置・数が不一致",
    )
    require(
        len(state["marks"]) == len(keys) == len(state["labels"]),
        "【組立】数直線の印か凡例が不足・重複",
    )
    for i, key in enumerate(keys):
        m = state["marks"][i]
        require(
            m["name"] == key
            and m["shape"] == KEYS[key][3]
            and m["fill"] == RGB
            and placed(m, measured[key])
            and abs(m["y"] - 10 - 20 * i) < 0.1,
            "【組立】数直線の印の形・色・位置が不一致",
        )
        value = format(displayed(measured[key]), "f").rstrip("0").rstrip(".")
        require(
            state["labels"][i] == [key, f"{MARKS[key]} {LABELS[key]} {value}{s.unit}", RGB],
            "【組立】数直線の凡例・値・単位が不一致",
        )
    expected = decimal_label(s.low) + decimal_label(s.high)
    if initial and keys:
        expected += "初期値の印と凡例"
    expected += "".join(label for _, label, _ in state["labels"])
    require(compact(plot.inner_text()) == compact(expected), "【組立】数直線に余分な説明・正答")
    if initial and keys:
        disclosure.locator("summary").press("Space")


def observe(root: Locator, s: Series, data: list[float]) -> dict[str, float]:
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
    check_line(root.locator(".line-plot"), s, data)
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


def check_prediction(root: Locator, p: Practice, index: int) -> None:
    s = p.series
    assert s
    t = p.trials[index]
    change = (
        f"{decimal_label(t.values[0])}{s.unit} を追加"
        if len(t.values) == 1
        else f"{int(t.values[0]) + 1}番目を {decimal_label(t.values[1])}{s.unit} に変更"
    )
    condition = t.condition + ("" if t.condition.endswith(tuple("。！？.?!")) else "。")
    task = (
        ("別の条件　" if index else "予想する　")
        + condition
        + "初期状態から "
        + change
        + "。"
        + t.question
        + f"（{LABELS[s.targets[index]]}）"
    )
    unit = "個" if s.targets[index] == "count" else s.unit
    expected = (
        f"{s.label}（{s.unit}）初期値に戻す初期値"
        + "、".join(map(decimal_label, s.data))
        + task
        + "".join(opt + unit for opt in t.options)
        + "予想を一つ選択 → 変更後の数直線と計算を確認数直線と計算を開く"
        + ("補足を読む" if root.locator(".practice-extra").count() else "")
    )
    require(
        compact(root.inner_text()) == compact(expected)
        and not root.locator(".line-key").is_visible()
        and not root.locator("output").is_visible()
        and not root.locator(".feedback").inner_text()
        and not any(t.why in root.inner_text() for t in p.trials),
        "【組立】予想前の条件不一致・制作指示・正答の混在",
    )


def exercise(root: Locator, p: Practice, log: list[dict[str, Any]]) -> None:
    if p.mode in ("derivative", "direction", "boundary"):
        exam(root, p, log)
        return
    s = p.series

    def record(action: str, data: list[float]) -> None:
        assert s is not None
        log.append(dict(action=action, data=data, observed=observe(root, s, data)))

    work = root.locator(".practice-work")
    if s:
        require(
            not root.locator("output").is_visible() and not root.locator(".line-key").is_visible(),
            "【組立】計算の先出し",
        )
        check_prediction(root, p, 0)
        require(root.locator(".initial").is_visible(), "初期データが読めない")
        work.locator("summary").press("Enter")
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
        work.locator("summary").press("Enter")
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
        work.locator("summary").press("Enter")
        record("reset", s.data)
        work.locator("summary").press("Enter")
    attempts = [(0, 1), (0, 0), (1, 0)]
    if s:
        attempts = [(0, j) for j in range(1, len(p.trials[0].options))] + [(0, 0), (1, 0)]
    for i, offset in attempts:
        wrong = bool(offset)
        trial = p.trials[i]
        choice = (trial.correct + offset) % len(trial.options)
        buttons = root.locator(".choices button" if s else ".predict .actions button")
        require(
            trial.question in root.inner_text() and trial.why not in root.inner_text(),
            "予想前の表示を確認",
        )
        if p.mode != "compare":
            require(not root.locator("output").is_visible(), "【組立】予想前の計算が見える")
        else:
            require(
                root.locator("output").inner_text() == "予想を選び、条件を試す",
                "【組立】比較前に制作指示・結果が混在",
            )
        unit = ""
        if s:
            unit = "個" if s.targets[i] == "count" else s.unit
            require(
                buttons.all_inner_texts() == [opt + unit for opt in trial.options],
                "【組立】選択肢か単位が不一致",
            )
            check_prediction(root, p, i)
            task = root.locator(".task").inner_text()
            require(
                "。。" not in task and decimal_label(trial.values[-1]) + s.unit in task,
                "【組立】操作の単位か句読点を確認",
            )
        buttons.nth(choice).click()
        if not s:
            root.get_by_role("button", name="この条件で試す").click()
        if p.mode != "compare":
            require(root.locator("output").is_visible(), "試行後の計算が見えない")
        feedback = root.locator(".feedback").inner_text()
        prediction = root.locator(".prediction").inner_text() if s else ""
        require(
            trial.why in prediction + feedback and ("予想どおり" in feedback) != wrong,
            "正誤か理由が不一致",
        )
        action = "wrong" if wrong else ("transfer" if i else "retry")
        if s:
            data = s.changed(trial.values)
            if offset <= 1:
                record(action, data)
            key = s.targets[i]
            number = format(displayed(s.measure(data)[key]), "f").rstrip("0").rstrip(".")
            result = f"試した結果　{LABELS[key]} {number}{unit}"
            require(
                prediction == prefix(p, i) + result, "【組立】途中式・結果・単位の表示順が不一致"
            )
            require(
                not wrong
                or feedback
                == f"予想は {trial.options[choice]}{unit}。計算結果と比べましょう。"
                + ("" if p.answer_order == "reason-first" else trial.why),
                "誤答と実測を比較できない",
            )
        else:
            require(
                trial.result in feedback and root.locator(".graph").is_visible(), "結果の表示がない"
            )
            if p.answer_order == "reason-first":
                require(
                    compact(trial.why + trial.result) in compact(feedback),
                    "【組立】理由と結論の順が違う",
                )
            if p.mode != "compare":
                values = root.locator('.knobs input[type="range"]').evaluate_all(
                    "els=>els.map(e=>e.valueAsNumber)"
                )
                require(values == trial.values, "操作値が不一致")
            else:
                observation = "条件と結果の比較" if instruction(p.observe) else p.observe
                require(
                    root.locator("output").inner_text() == observation,
                    "【組立】比較後の観察文が不一致",
                )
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


CITED = re.compile(r"\{\{[A-Za-z0-9][A-Za-z0-9_.-]*\}\}|\[\d+\]")


def compact(text: str) -> str:
    """空白と出典を除いた文。設計の印 {{キー}} は、ページでは番号 [n] になる。"""
    return "".join(CITED.sub("", text).split())


def decimal_label(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".") if value else "0"


def prefix(p: Practice, i: int) -> str:
    trial = p.trials[i]
    if p.answer_order == "reason-first":
        return trial.why + "　"
    if p.answer_order == "ascending-first" and p.series:
        seq = sorted(p.series.changed(trial.values))
        return f"昇順（{p.series.unit}）" + "、".join(map(decimal_label, seq)) + "　"
    return ""


def read_answers(root: Locator, practice: Practice, extra: str) -> None:
    """閉じた紙面全体と、一問ずつ開き直した紙面を照合する。"""
    require(root.is_visible(), "紙面の設問がない")
    parts = []
    positions = []
    answers = []
    if s := practice.series or practice.number_line:
        plot = root.locator(":scope > .line-plot")
        check_line(plot, s, s.data, initial=True)
        parts.append(f"{s.label}（{s.unit}）" + "、".join(map(decimal_label, s.data)))
        parts.append(plot.inner_text())
    for n, trial in enumerate(practice.trials, 1):
        parts.append(trial.condition)
        unit = ""
        if practice.series:
            unit = "個" if practice.series.targets[n - 1] == "count" else practice.series.unit
            v = trial.values
            change = (
                f"{decimal_label(v[0])}{practice.series.unit}を追加"
                if len(v) == 1
                else f"{int(v[0]) + 1}番目を{decimal_label(v[1])}{practice.series.unit}に変更"
            )
            parts.append(f"（初期状態から{change}）")
        parts.extend(
            [trial.question, "／".join(x + unit for x in trial.options), f"問{n}の答えと理由"]
        )
        answers.append(
            prefix(practice, n - 1)
            + trial.result
            + unit
            + ("" if practice.answer_order == "reason-first" else trial.why)
        )
        positions.append(len(parts))
    if extra:
        parts.append("補足を読む")
        positions.append(len(parts))
    closed = compact("".join(parts))
    require(compact(root.inner_text()) == closed, "【組立】解答前の紙面に漏れ・重複・不足")
    boxes = root.locator(".practice-trial details, details.practice-extra")
    if extra:
        answers.append(extra)
    require(boxes.count() == len(answers), "【組立】解答欄の数が違う")
    for i, answer in enumerate(answers):
        box = boxes.nth(i)
        summary = box.locator("summary")
        require(not box.locator("p").is_visible(), "【組立】予想前に解答が見える")
        summary.press("Enter")
        pos = positions[i]
        chart = ""
        if practice.series and i < len(practice.trials):
            plot = box.locator(".line-plot")
            check_line(plot, practice.series, practice.series.changed(practice.trials[i].values))
            chart = plot.inner_text()
        opened = compact("".join([*parts[:pos], answer, chart, *parts[pos:]]))
        require(compact(root.inner_text()) == opened, "【組立】開いた問以外の解答が混在")
        require(
            box.locator("p").is_visible()
            and compact(box.locator("p").inner_text()) == compact(answer),
            "【組立】展開後の解答・理由・補足が読めない",
        )
        summary.press("Space")
        require(compact(root.inner_text()) == closed, "【組立】閉じた後も答えが残る")


def same_steps(tree: "ElementTree.ElementTree[Any]", spec: Diagram) -> bool:
    """手順と分岐が設計どおり描けているか。折り返しで省いた行の端の空白は違いにしない。"""
    labels = "".join(t.text or "" for t in tree.findall("./{*}text"))
    branches = ["".join(t.text or "" for t in g.findall("{*}text")) for g in tree.findall("./{*}g")]
    return (
        compact(labels) == compact("".join(spec.labels))
        and [compact(b) for b in branches] == [compact(b) for b in spec.branches]
        and len(tree.findall("./{*}g/{*}path")) == len(spec.branches)
        and len(tree.findall("./{*}path")) == len(spec.labels) - 1 + bool(branches)
    )


def check_figure(root: Locator, spec: Diagram, path: Path) -> None:
    img = root.page.locator(f'img.lesson-diagram[src="../images/{path.name}"]')
    require(img.count() == 1 and img.is_visible(), "【組立】手順図がないか重複")
    img.scroll_into_view_if_needed()
    require(
        img.evaluate(
            "async e=>{try {await e.decode(); return e.naturalWidth>0} catch {return false}}"
        ),
        "【組立】手順図が読めない",
    )
    before = img.evaluate("(img,el)=>!!(img.compareDocumentPosition(el)&4)", root.element_handle())
    require(before == (spec.position == "before"), "【組立】手順図と演習の順が逆")
    try:
        tree = ElementTree.parse(path)
    except (ElementTree.ParseError, OSError) as exc:
        raise ValueError("【組立】手順図が不正") from exc
    require(same_steps(tree, spec), "【組立】手順か分岐が不一致")
    branches = spec.branches
    description = (
        " → ".join(spec.labels) if diagram_instruction(spec.description) else spec.description
    )
    if branches:
        description += "　場合分け：" + " ／ ".join(branches)
    alt = img.get_attribute("alt")
    require(
        alt == description
        and alt == tree.findtext("{*}title")
        and compact(description) == compact(img.locator("..").locator("figcaption").inner_text()),
        "【組立】図の説明か分岐が不足",
    )


def probe(job: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    observations = {}
    url = ROOT + "chapters/" + Path(job["page"]).name
    files = {
        ROOT + "assets/" + name: Path(job["assets"]) / name
        for name in (
            "series.js",
            "series.css",
            "stage.js",
            "stage.css",
            "inline.js",
            "inline.css",
            "lesson.css",
            "book.css",
        )
    }

    figures = {}
    page_path = Path(job["page"])
    for case in job["cases"]:
        if case.get("svg"):
            name = f"lesson-{page_path.stem}-{case['figure_suffix']}.svg"
            if not re.fullmatch(r"lesson-ch[0-9]{2}-[0-9.]+-[0-9]+[.]svg", name):
                return dict(errors=["【組立】図の番号が不正"])
            path = page_path.parent.parent / "images" / name
            files[ROOT + "images/" + name] = path
            figures[case["id"]] = path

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
        static = browser.new_page(
            java_script_enabled=False,
            service_workers="block",
            viewport={"width": 320, "height": 800},
        )
        static.set_default_timeout(2000)
        static.route("**/*", route)
        static.goto(url, wait_until="load")
        page = browser.new_page(
            viewport={"width": 320, "height": 800}, service_workers="block", reduced_motion="reduce"
        )
        page.set_default_timeout(2400)
        page.route("**/*", route)
        page.on("pageerror", lambda _: errors.append("教材スクリプトの実行エラー"))
        page.goto(url, wait_until="load")
        # 設計上の配置だけでなく、JS の有無それぞれで実際の見出しと図を対応させる。
        for mode, doc in (("JSなし", static), ("JSあり", page)):
            sections = doc.evaluate(r"""()=>{
                const sections=[];
                let part;
                for(const el of document.querySelectorAll("h2,h3,p,li,.line-plot")){
                    if(el.matches(".line-plot")){
                        if(part) part.plots.push([...el.querySelectorAll("[data-mark]")]
                            .map(m=>m.dataset.mark));
                        continue;
                    }
                    if(el.closest('[id^="learn-"],pre,nav,code')) continue;
                    if(el.matches("h2")){
                        const id=el.innerText.trim().match(/^([0-9]+(?:\.[0-9]+)+)(?:\s|$)/);
                        part=id?{id:id[1],text:[],plots:[]}:null;
                        if(part) sections.push(part);
                    }
                    if(part && el.checkVisibility()){
                        const copy=el.cloneNode(true);
                        copy.querySelectorAll("code,pre,[id^=learn-]").forEach(e=>e.remove());
                        part.text.push(copy.textContent);
                    }
                }
                return sections;
            }""")
            for section in sections:
                text = "\n".join(section["text"])
                if section["plots"] and wrong_mark(text):
                    errors.append(f"{section['id']} {mode} 本文の色・形と凡例が不一致")
                if missing_line(text, [set(x) for x in section["plots"]]):
                    errors.append(f"{section['id']} {mode} 本文と同じ節の数直線・印が不一致")
        for case in job["cases"]:
            key = case["id"]
            root = page.locator("#" + key)
            observations[key] = []
            try:
                practice = Practice.model_validate(case["practice"])
                if key in figures:
                    for doc in (static, page):
                        check_figure(
                            doc.locator("#" + key),
                            Diagram.model_validate(case["svg"]),
                            figures[key],
                        )
                extra = supplement(practice, case.get("fallback", ""))
                read_answers(static.locator("#" + key), practice, extra)
                observations[key].append(dict(action="static"))
                if practice.mode == "paper":
                    read_answers(root, practice, extra)
                    observations[key].append(dict(action="paper"))
                else:
                    if extra:
                        more = root.locator(".practice-extra")
                        require(not more.locator("p").is_visible(), "補足の先出し")
                        more.locator("summary").press("Enter")
                        require(extra in more.inner_text(), "展開後の補足がない")
                        more.locator("summary").press("Enter")
                    exercise(root, practice, observations[key])
            except Error:
                errors.append(f"{key} 操作不能。要素・読み込み・配置を確認")
            except ValueError as exc:
                errors.append(f"{key} {exc}")
        browser.close()
    return dict(engine="chromium", width=320, observations=observations, errors=errors)


if __name__ == "__main__":
    print(json.dumps(probe(json.load(sys.stdin))))
