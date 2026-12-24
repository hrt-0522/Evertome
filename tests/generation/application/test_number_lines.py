"""数値欄だけ正しい教材も、読者の目に見える図で落とす。"""

from tools import needs_tools

from evertome.generation.adapters.rendering.learning import probe
from evertome.generation.application.phases.plan import simulated
from evertome.generation.application.site import quality
from evertome.generation.application.site.lessons import insert, practice_problems
from evertome.generation.domain.design import Explanation, Interaction, reader_errors, satisfies
from evertome.generation.domain.layout import BookPaths

from .test_series import sample


def fixture():
    point = dict(simulated.paper("距離"), practice=dict(sample(), anchor="距離"))
    return dict(quality_version=2, sections=[dict(id="1.1", points=[point])]), point


def test_only_comparable_positions_and_reader_copy():
    _, point = fixture()
    obj = Explanation.model_validate(point)
    assert not satisfies(
        obj, Interaction(mode="series", requirement="数直線に最小値と最大値の印を付ける")
    )
    assert not satisfies(obj, Interaction(mode="series", requirement="数直線に範囲幅の印を付ける"))
    assert not satisfies(obj, Interaction(mode="series", requirement="平均と最小値の両方に印"))
    assert satisfies(obj, Interaction(mode="series", requirement="平均と中央値の両方に印"))
    p = obj.practice
    p.action = "読者に値を追加させる。"
    p.observe = "平均と中央値を比較する。"
    p.trials[0].condition = "一つの値が大きくなる。"
    errors = " ".join(reader_errors(obj, "です・ます"))
    assert all(key in errors for key in ("action", "observe", "condition"))
    assert "action" in " ".join(reader_errors(obj, ""))
    p.action, p.observe = "点の移動", "二つの印"
    p.trials[0].condition = "追加 45.5 m"
    assert not reader_errors(obj, "です・ます")


def test_prose_needs_a_line_in_the_same_section():
    detail, point = fixture()
    detail["sections"].append(dict(id="1.2", points=[simulated.paper("気温")]))
    text = (
        "<h2>1.1 距離</h2><p>距離</p><!--material:1.1:1:series-->"
        "<h2>1.2　気温</h2><p>気温を数直線で示します。</p><!--material:1.2:1:paper-->"
    )
    assert any("数直線" in e and "1.2" in e for e in practice_problems(detail, text))
    assert not practice_problems(
        detail, text.replace("数直線で示します", "数直線ではなく表で示します")
    )
    assert not practice_problems(detail, text.replace("数直線で示します", "数直線なしで考えます"))


@needs_tools("chromium")
def test_drawn_comparison_and_tampering(tmp_path):
    paths = BookPaths(tmp_path)
    detail, point = fixture()
    point["practice"].update(action="読者に点を移動させる", observe="観察させる")
    fragment = (
        "<h2>1.1 距離</h2><p>距離の平均と中央値を数直線の印で比べます。</p>"
        "<!--material:1.1:1:series-->"
    )
    html, errors = insert(paths, "ch01", detail, fragment, None)
    assert not errors
    page = paths.page_path("ch01")
    page.parent.mkdir(parents=True)
    job = dict(
        page=str(page), assets=str(paths.stylesheet_path.parent), cases=quality.cases(detail)
    )

    def check(body):
        page.write_text('<meta charset="utf-8">' + body)
        return probe(job)["errors"]

    assert not (issues := check(html)), issues
    assert "移動させる" not in html and "観察させる" not in html
    assert 'data-mark="mean"' in html and 'data-mark="median"' in html
    assert check(html.replace("平均と中央値を数直線", "最大値と最小値を数直線"))
    assert check(
        html.replace('<svg class="line-axis"', '<p>平均は8分です。</p><svg class="line-axis"', 1)
    )
    assert check(html.replace("#573c90", "#ff0000", 1))
    assert check(html.replace("平均と中央値を数直線", "平均は赤い三角。平均と中央値を数直線"))
    assert check(html.replace('data-mark="median"', 'data-mark="min"', 1))
    assert check(html.replace("中央値 4分", "中央値 5分", 1))
    js = paths.stylesheet_path.parent / "series.js"
    source = js.read_text()
    js.write_text(
        source.replace(
            "mark.setAttribute(",
            'if (k==="median" && data.length > s.data.length) mark.remove(); mark.setAttribute(',
        )
    )
    assert check(html)
    js.write_text(
        source.replace(
            "const k = mark.dataset.mark;",
            """
        const k = mark.dataset.mark;
        if (data.length > s.data.length) mark.setAttribute("fill","red");
    """,
        )
    )
    assert check(html)
    for bad in [
        'root.querySelector("[data-mark=median]").remove()',
        'root.querySelector("[data-mark=mean]").setAttribute("transform","translate(200,10)")',
        'root.querySelector("[data-legend=mean]").style.display="none"',
        'root.querySelector(".prediction").textContent="読者に点を移動させる"',
    ]:
        js.write_text(
            source + '\nfor(const root of document.querySelectorAll("[data-series]")){' + bad + "}"
        )
        assert check(html), bad
    assert insert(paths, "ch01", detail, fragment, None) == (html, [])
    assert not check(html)


@needs_tools("chromium")
def test_static_paper_plot_with_repeated_negative_points(tmp_path):
    paths = BookPaths(tmp_path)
    pt = simulated.paper("気温")
    pt["practice"]["number_line"] = dict(
        label="観測",
        unit="℃",
        low=-5,
        high=5,
        step=0.5,
        data=[-2.5, -2.5, 1, 4],
        metrics=["min", "max", "mean", "median"],
    )
    detail = dict(quality_version=2, sections=[dict(id="1.1", points=[pt])])
    fragment = (
        "<h2>1.1 気温</h2><p>気温の最小値と最大値を数直線で比べます。</p>"
        "<!--material:1.1:1:paper-->"
    )
    html, errors = insert(paths, "ch01", detail, fragment, None)
    assert not errors and "series.js" not in html
    page = paths.page_path("ch01")
    page.parent.mkdir(parents=True)
    job = dict(
        page=str(page),
        assets=str(paths.stylesheet_path.parent),
        cases=quality.cases(detail, paper=True),
    )

    def check(body):
        page.write_text('<meta charset="utf-8">' + body)
        return probe(job)["errors"]

    assert not (issues := check(html)), issues
    assert check(html.replace("M16 0H304", "M16 0H30"))
    assert check(html.replace('class="line-axis"', 'class="missing"'))
    assert check(html.replace("最小値 -2.5℃", "最小値 1℃"))
    assert insert(paths, "ch01", detail, fragment, None) == (html, [])


async def test_assignment_and_style_return_to_the_correct_planners(book, run_plan):
    from evertome.entrypoints.bootstrap import open_book

    visits = []

    def respond(options, prompt, services):
        data = simulated.respond(options, prompt, services)
        role = options.output_format["schema"]["title"]
        visits.append((role, prompt))
        if role == "Outline":
            data["parts"] = data["parts"][:1]
            part = data["parts"][0]
            part["chapters"] = part["chapters"][:1]
            part["chapters"][0]["interactions"] = [
                dict(
                    mode="paper",
                    requirement="数直線で最小値と最大値を比較",
                    metrics=["min"] if len(visits) == 1 else ["min", "max"],
                )
            ]
        elif role == "PartDetail":
            point = data["chapters"][0]["sections"][0]["points"][0]
            point["goal"] = "数直線で端の位置を読む"
            p = point["practice"]
            if sum(k == "Outline" for k, _ in visits) == 1:
                point.update(
                    kinds=["svg"], svg=dict(description="手順の図です。", labels=["測定", "記録"])
                )
                p["action"] = "読者に点を動かさせる。"
                p["observe"] = "位置の差を比較する。"
                p["trials"][0]["condition"] = "測定値が変わる。"
            else:
                p["number_line"] = dict(
                    label="測定値", unit="m", data=[1, 3, 5], low=0, high=10, metrics=["min", "max"]
                )
        elif role == "PlanReview":
            data["errors"] = []
        return data

    await run_plan(book, respond)
    assert [k for k, _ in visits] == [
        "Outline",
        "PartDetail",
        "Outline",
        "PartDetail",
        "PlanReview",
    ]
    assert "metrics" in visits[2][1]
    assert all(
        key in visits[3][1]
        for key in ("【設計】action", "【設計】observe", "trials[0].condition", "数直線")
    )
    assert not open_book(book).plan.latest_design()["unresolved"]


@needs_tools("chromium")
def test_compare_keeps_reviewed_observation_only_after_prediction(tmp_path):
    from .site.test_lessons import weather

    paths = BookPaths(tmp_path)
    detail, intro, marker = weather()
    detail["quality_version"] = 1
    p = detail["sections"][0]["points"][0]["practice"]
    page = paths.page_path("ch01")
    page.parent.mkdir(parents=True)
    for observation, expected in [
        ("水滴の有無", "水滴の有無"),
        ("読者に水滴の有無を比較させる", "条件と結果の比較"),
    ]:
        p.update(action="読者に天気を選ばせる", observe=observation)
        html, errors = insert(paths, "ch01", detail, intro + marker, None)
        assert not errors and "読者に" not in html
        page.write_text('<meta charset="utf-8">' + html)
        report = probe(
            dict(
                page=str(page),
                assets=str(paths.stylesheet_path.parent),
                cases=quality.cases(detail),
            )
        )
        assert not report["errors"], report
        rows = report["observations"]["learn-1-1-1"]
        assert [row["output"] for row in rows if "output" in row] == [expected] * 3
