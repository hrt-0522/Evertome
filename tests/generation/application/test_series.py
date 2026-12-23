import dataclasses
import json
from copy import deepcopy

from book_fixtures import REQUIREMENTS
from tools import needs_tools

from evertome.common.files import write_json_atomic
from evertome.entrypoints import bootstrap
from evertome.entrypoints.bootstrap import book_app, make_runner, open_book
from evertome.entrypoints.verify_learning import audit
from evertome.generation.adapters.rendering.browser import BrowserRenderer
from evertome.generation.application.app import FINISH_GRAPH, WRITE_GRAPH, respond
from evertome.generation.application.phases.plan import simulated
from evertome.generation.application.site import quality
from evertome.generation.application.site.rebuild import build_site_from_sources
from evertome.generation.domain.design import Practice, practice_errors
from evertome.generation.domain.series import unmet


def sample():
    return dict(
        mode="series",
        anchor="待ち時間",
        action="一人の時間を変更",
        observe="代表値の差",
        misconception="最大が変わると中央も必ず変わる",
        series=dict(
            label="待ち時間",
            unit="分",
            data=[2, 3, 4, 5, 6],
            low=0,
            high=40,
            metrics=["mean", "median", "range"],
            targets=["mean", "median"],
        ),
        trials=[
            dict(
                condition="最後の人が遅れる",
                values=[4, 26],
                question="全員で均すと何分？",
                options=["4", "8"],
                correct=1,
                result="8",
                why="増加分20を5人で分けるため4分増える",
            ),
            dict(
                condition="一人が加わる",
                values=[30],
                question="並べた中央は何分？",
                options=["4.5", "7"],
                correct=0,
                result="4.5",
                why="偶数個になると中央の4と5を均すため",
            ),
        ],
    )


def test_measurements_and_missed_requirements():
    p = Practice.model_validate(sample())
    assert not practice_errors(p)
    needs = {"constraints": ["数直線上で値を足す・動かすと平均と中央値がその場で変わる"]}
    assert unmet(needs, [])
    assert not unmet(needs, [p])
    for key, value in [
        ("result", "4"),
        ("correct", 0),
        ("values", [8, 20]),
        ("options", ["8", "8"]),
    ]:
        q = deepcopy(p)
        setattr(q.trials[0], key, value)
        assert practice_errors(q)


@needs_tools("chromium", "tailwind")
async def test_series_graph(book, run_plan, monkeypatch):
    monkeypatch.setattr(
        bootstrap, "BrowserRenderer", lambda **kwargs: BrowserRenderer(offline=True)
    )
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, {"name": "待ち時間"})
    s.intake.commit(dict(REQUIREMENTS, goals=["数直線で値を動かすと平均と中央値がその場で変わる"]))
    plans = []

    def plan(options, prompt, services):
        schema = options.output_format["schema"]["title"]
        if schema == "PlanReview":
            return dict(errors=[], summary="再計算した")
        data = simulated.respond(options, prompt, services)
        if schema == "Outline":
            data["parts"] = data["parts"][:1]
            data["parts"][0]["chapters"] = data["parts"][0]["chapters"][:1]
        if schema == "PartDetail":
            plans.append(prompt)
            point = simulated.paper("待ち時間")
            if len(plans) == 1:
                point["practice"]["mode"] = "compare"
            else:
                point["practice"] = sample()
            data["chapters"][0]["sections"][0]["points"] = [point]
        return data

    assert (await run_plan(book, plan)).outcome == "planned"
    assert len(plans) == 2 and "要件未達" in plans[-1]
    reviews = []

    def agent(options, prompt, services):
        data = respond(options, prompt, services)
        if options.output_format["schema"]["title"] in (
            "PartConsistencyReview",
            "CrossConsistencyReview",
        ):
            data["findings"] = []
        if (
            options.output_format["schema"]["title"] == "ContentReview"
            and "## 操作実測と査読" in prompt
        ):
            reviews.append(prompt)
            data["learning_checks"] = [
                dict(
                    chapter="ch01",
                    id="learn-1-1-1",
                    anchor="待ち時間",
                    diagnosis="総和と順序の混同",
                    transfer="偶数個では中央二つを使う",
                    actual=[80 if len(reviews) == 1 else 8, 4.5],
                )
            ]
        return data

    app = dataclasses.replace(book_app(book, WRITE_GRAPH), simulation_responder=agent)
    assert (
        await make_runner(app, simulate=True, simulate_step=0).start(WRITE_GRAPH, {})
    ).outcome == "written"
    first = s.chapter_rounds.round_file("ch01", 1, 1, "quality")
    assert first and any("査読値" in x for x in first["problems"]), first
    assert len(reviews) == 2 and "chromium" in reviews[-1]
    app = dataclasses.replace(book_app(book, FINISH_GRAPH), simulation_responder=agent)
    assert (
        await make_runner(app, simulate=True, simulate_step=0).start(FINISH_GRAPH, {})
    ).outcome == "finished"
    proof = audit(book)
    assert not proof["passed"] and any("代役" in x for x in proof["problems"])
    assert proof["calls"] and all(
        a["source"] == "substitute" and a["output"] for a in proof["calls"]
    )
    assert proof["chapters"]["ch01"]["measurement"]["engine"] == "chromium"
    # 判定器の正常系だけをメモリ上の架空の SDK 応答で確認。実行記録は変更しない。
    from evertome.entrypoints import verify_learning

    with monkeypatch.context() as scenario:
        rows = [dict(row, source="claude-agent-sdk") for row in proof["calls"]]
        scenario.setattr(verify_learning, "calls", lambda _: rows)
        checked = audit(book)
        assert checked["passed"], checked["problems"]
    assert not build_site_from_sources(s)
    report = json.loads((s.paths.write_dir / "measurements/ch01.json").read_text())
    assert report["observations"]["learn-1-1-1"][-1]["observed"]["median"] == 4.5
    detail = s.plan.latest_design()["parts"][0]["chapters"][0]
    asset = s.paths.stylesheet_path.parent / "series.js"
    asset.write_text(asset.read_text().replace("mean: total / (1000 * count)", "mean: total"))
    assert any("再計算" in x for x in quality.measure(s.paths, "ch01", detail, s.renderer))
    asset.write_text("")
    assert quality.measure(s.paths, "ch01", detail, s.renderer)
    receipt = s.paths.rounds_dir("ch01") / "1-2/quality.json"
    saved = receipt.read_bytes()
    changed = json.loads(saved)
    changed["measurements"]["ch01"]["observations"] = {}
    write_json_atomic(receipt, changed)
    assert quality.approval_errors(s.paths, "ch01", detail)
    receipt.write_bytes(saved)
    assert not quality.approval_errors(s.paths, "ch01", detail)
    review = s.paths.rounds_dir("ch01") / "1-2/content.json"
    original = review.read_bytes()
    review.write_text("{}")
    assert quality.approval_errors(s.paths, "ch01", detail)
    review.write_bytes(original)
    draft = s.paths.draft_path("ch01")
    draft.write_text(draft.read_text() + "\n")
    assert quality.approval_errors(s.paths, "ch01", detail)


def test_other_observations_and_shallow_repetition():
    data = sample()
    data["series"].update(
        metrics=["change", "sum", "min", "max", "count"], targets=["change", "sum"]
    )
    first, second = data["trials"]
    first.update(
        options=["23", "24"], result="24", question="先頭との差は？", why="最後から最初を引く"
    )
    second.update(options=["50", "20"], result="50", question="総時間は？", why="全員の時間を足す")
    p = Practice.model_validate(data)
    assert not practice_errors(p)
    assert p.series.measure(p.series.changed([30])) == dict(
        change=28, sum=50, min=2, max=30, count=6
    )
    p.trials[1].why = p.trials[0].why + "２"
    assert any("反復" in msg for msg in practice_errors(p))


async def test_declared_operation_cannot_silently_downgrade(book, run_plan):
    from evertome.generation.application.phases.plan.nodes import MAX_ROUNDS

    s = open_book(book)
    s.intake.commit(dict(REQUIREMENTS, constraints=["温度記録の前後の差を調べたい"]))
    attempts = []

    def plan(options, prompt, services):
        data = simulated.respond(options, prompt, services)
        title = options.output_format["schema"]["title"]
        if title == "Outline":
            data["parts"][0]["chapters"][0]["interactions"] = [
                dict(requirement="温度記録の前後の差", mode="series", metrics=["change"])
            ]
        if title == "PartDetail" and data["part_id"] == "p1":
            attempts.append(prompt)
        return data

    assert (await run_plan(book, plan)).outcome == "planned"
    assert len(attempts) == MAX_ROUNDS and "要件未達" in attempts[-1]
    assert quality.gaps(s.plan.latest_design())
    assert any("要件未達" in p for p in build_site_from_sources(s))


def test_union_diagnostics_never_echo_arbitrary_values():
    import pytest
    from pydantic import BaseModel, ValidationError, model_validator

    from evertome.generation.application.validation import diagnostics

    class Nested(BaseModel, extra="forbid"):
        title: str

        @model_validator(mode="after")
        def reject(self):
            raise ValueError(self.title)

    class Answer(BaseModel):
        entries: list[str | Nested]

    with pytest.raises(ValidationError) as error:
        Answer.model_validate(
            {"entries": [{"title": "SECRET_MESSAGE"}, {"title": "X", "SECRET_KEY": "SECRET_VALUE"}]}
        )
    message = diagnostics(error.value, Answer)
    assert "SECRET" not in message and "文字列で指定" not in message
    assert "entries[0]" in message and "entries[1]" in message


def test_only_explicit_observations_and_precise_trial_diagnostics():
    p = Practice.model_validate(sample())
    req = {
        "constraints": ["数直線で値を動かすと平均と中央値が変わる", "個数は奇数。合計時間は短く"]
    }
    assert not unmet(req, [p])
    assert not unmet({"theme": "平均的な読者がスライダーで音量を操作して試す"}, [])
    assert not unmet({"theme": "初期値を動かして速度を比べる"}, [])
    assert unmet({"goals": ["数直線で値を動かし、最大値と最小値を表示する"]}, [p])
    for field, value, hint in [
        ("values", [5, 3], "0〜4"),
        ("values", [0, 2], "同じ"),
        ("values", [2, 45], "範囲"),
        ("values", [2, 3.5], "刻み"),
        ("result", "8分", "result"),
        ("options", ["8", "8.0"], "重複"),
        ("options", ["7.9999999", "8"], "小数"),
        ("correct", 0, "correct"),
    ]:
        q = deepcopy(p)
        setattr(q.trials[0], field, value)
        errors = practice_errors(q)
        assert any("trials[0]" in e and hint in e for e in errors), errors


def test_rounding_for_repeating_mean_and_decimal_steps():
    p = Practice.model_validate(sample())
    p.series.step = 0.1
    p.trials[0].values = [2.1]
    p.trials[0].result = "3.683333"
    p.trials[0].options = ["3", "3.683333"]
    assert not practice_errors(p)
    p.trials[0].result = "3.68"
    assert any("3.683333" in e and "result" in e for e in practice_errors(p))


def test_final_proof_needs_both_reviews_in_the_accepted_run():
    from evertome.entrypoints.verify_learning import final_evidence

    verdict = dict(
        run="finish-run",
        attempt=2,
        round=1,
        revision="r0007",
        passed=True,
        review_hashes={"content": "a" * 64, "citations": "b" * 64},
    )
    rows = [
        dict(
            run="finish-run",
            chapter="r0007",
            revision="r0007",
            attempt=2,
            round=1,
            role=role,
            review=receipt,
            outcome="done",
        )
        for role, receipt in [
            ("fixer", None),
            ("revision_content_reviewer", "a" * 64),
            ("revision_citation_reviewer", "b" * 64),
        ]
    ]
    assert final_evidence("ch03", verdict, rows, {"r0007": ["ch03"]})
    assert not final_evidence("ch04", verdict, rows, {"r0007": ["ch03"]})
    for field, value in [
        ("run", "old"),
        ("chapter", "ch03"),
        ("revision", "r0006"),
        ("attempt", 1),
        ("round", 2),
        ("role", "citation_reviewer"),
        ("review", "a" * 64),
        ("outcome", "error"),
    ]:
        assert not final_evidence(
            "ch03", verdict, [*rows[:2], dict(rows[2], **{field: value})], {"r0007": ["ch03"]}
        )


def test_numeric_options_and_result_need_strings_without_echoing_input():
    import pytest
    from pydantic import ValidationError

    from evertome.generation.application.validation import diagnostics

    data = sample()
    data["trials"][0].update(options=[12345678, "1"], result=12345678)
    with pytest.raises(ValidationError) as exc:
        Practice.model_validate(data)
    message = diagnostics(exc.value, Practice)
    assert "trials[0].options[0]" in message and "trials[0].result" in message
    assert "引用符" in message and "12345678" not in message


def test_plan_review_cannot_substitute_another_run_or_round():
    from evertome.entrypoints.verify_learning import plan_evidence

    report = dict(requirements="requirements", parts={"p1": "part"})
    plan = dict(report, run="plan", round=3, errors=[])
    rows = [
        dict(run="plan", role="planner_outline"),
        dict(run="plan", role="planner_detail", part="p1"),
        dict(run="plan", role="plan_reviewer", round=3),
    ]
    assert plan_evidence(plan, report, rows)
    for change in [dict(run="old"), dict(round=2), dict(role="planner_detail", part="p2")]:
        assert not plan_evidence(plan, report, [*rows[:2], dict(rows[2], **change)])


def test_decimal_midpoints_and_small_output_noise():
    from decimal import Decimal

    from evertome.generation.domain.series import displayed

    assert displayed(-0.0000625) == Decimal("-0.000063")
    assert displayed(0.0000625) == Decimal("0.000063")
    assert displayed(0.1 + 0.2) == displayed(0.3)


def test_finish_matches_required_groups_run_and_contents():
    from evertome.entrypoints.verify_learning import finish_errors
    from evertome.generation.domain.evidence import fingerprint

    groups = [dict(id="p1", figures=[])]
    reviews = [dict(name="p1-text"), dict(name="zz-cross")]
    finish = dict(run="finish", reviews=reviews)
    rows = [
        dict(run="finish", role=role, review=fingerprint(review))
        for role, review in zip(["part_reviewer", "cross_reviewer"], reviews, strict=True)
    ]
    assert not finish_errors(groups, finish, rows)
    assert finish_errors([dict(id="p1", figures=["fig"])], finish, rows)
    assert finish_errors(groups, dict(finish, run="other"), rows)
    reviews[0]["summary"] = "changed"
    assert finish_errors(groups, finish, rows)


@needs_tools("chromium")
def test_series_closed_calculation_and_observation_with_same_plan(tmp_path):
    from evertome.generation.adapters.rendering.learning import probe
    from evertome.generation.application.site.lessons import insert
    from evertome.generation.domain.layout import BookPaths

    paths = BookPaths(tmp_path)
    point = simulated.paper("待ち時間")
    point.update(practice=sample(), fallback="合計に20分を足して5人で割ると8分です。")
    detail = dict(quality_version=2, sections=[dict(id="1.1", points=[point])])
    fragment = "<h2>1.1 時間</h2><p>待ち時間を比べます。</p><!--material:1.1:1:series-->"
    page = paths.page_path("ch01")
    page.parent.mkdir(parents=True, exist_ok=True)
    job = dict(
        page=str(page), assets=str(paths.stylesheet_path.parent), cases=quality.cases(detail)
    )
    html, errors = insert(paths, "ch01", detail, fragment, None)
    assert not errors

    def inspect(body):
        page.write_text('<meta charset="utf-8">' + body)
        return probe(job)["errors"]

    assert "2、3、4、5、6" in html and "2.0、" not in html
    assert inspect(html.replace("<details", "<p>平均は8分です。</p><details", 1))
    rebuilt, errors = insert(paths, "ch01", detail, fragment, None)
    assert not errors and rebuilt == html
    assert not (issues := inspect(rebuilt)), issues


@needs_tools("chromium")
def test_branch_before_paper_and_ordered_series(tmp_path):
    from evertome.generation.adapters.rendering.learning import probe
    from evertome.generation.application.site.lessons import insert
    from evertome.generation.domain.layout import BookPaths

    paths = BookPaths(tmp_path)
    paper = simulated.paper("個数の確認")
    paper.update(
        kinds=["svg"],
        svg=dict(
            position="before",
            labels=["小さい順に並べる", "個数の確認"],
            branches=["奇数の場合は中央の一つ", "偶数の場合は中央の二つの平均"],
            description="個数に応じて中央値の求め方を選びます。",
        ),
    )
    paper["practice"].update(
        answer_order="reason-first",
        trials=[
            dict(
                condition="9、1、5分",
                question="3人の中央値は？",
                options=["5分", "1分"],
                correct=0,
                result="中央値は5分です。",
                why="昇順では1、5、9分。中央は2番目です。",
            ),
            dict(
                condition="8、3、1、5分",
                question="4人の中央値は？",
                options=["3分", "4分"],
                correct=1,
                result="中央値は4分です。",
                why="昇順では1、3、5、8分。中央の3分と5分を平均します。",
            ),
        ],
    )
    series = sample()
    series["answer_order"] = "ascending-first"
    series["trials"][0]["condition"] += "。"
    series["trials"][0]["options"].append("12")
    series["series"]["data"] = [3, 2, 4, 5, 6]
    point = dict(simulated.paper("待ち時間"), practice=series)
    detail = dict(quality_version=2, sections=[dict(id="1.1", points=[paper, point])])
    fragment = (
        "<h2>1.1 時間</h2><p>個数の確認です。</p><!--material:1.1:1:paper-->"
        "<p>待ち時間を比べます。</p><!--material:1.1:2:series-->"
    )
    page = paths.page_path("ch01")
    page.parent.mkdir(parents=True, exist_ok=True)
    job = dict(
        page=str(page),
        assets=str(paths.stylesheet_path.parent),
        cases=quality.cases(detail, paper=True),
    )
    html, errors = insert(paths, "ch01", detail, fragment, None)
    assert not errors
    assert html.index("lesson-diagram") < html.index("learn-1-1-1")
    assert html.index("昇順では1、5、9分") < html.index("中央値は5分です。")
    assert "4分 ／ 8分 ／ 12分" in html
    assert "2、3、4、5、26" in html

    def inspect(body):
        page.write_text('<meta charset="utf-8">' + body)
        return probe(job)["errors"]

    assert insert(paths, "ch01", detail, fragment, None) == (html, [])
    assert not (issues := inspect(html)), issues
    assert inspect(html.replace("4分 ／", "4 ／"))
    assert inspect(html.replace("2、3、4、5、26", "26、5、4、3、2"))
    figure, rest = html.split("</figure>", 1)
    assert inspect(rest + figure + "</figure>")
    svg = paths.images_dir / "lesson-ch01-1.1-1.svg"
    svg.write_text(svg.read_text().replace("奇数の場合", "偶数の場合"))
    assert any("分岐" in e for e in inspect(html))
    assert insert(paths, "ch01", detail, fragment, None) == (html, [])
    assert not inspect(html)


def test_order_constraints_on_one_point_and_non_answer_supplement():
    from evertome.generation.application.site.lessons import practice_problems
    from evertome.generation.domain.design import Explanation, Interaction, reader_errors, satisfies

    extra = "時間は窓口までの移動を含みません。"
    point = dict(simulated.paper("待ち時間"), practice=sample(), fallback=extra)
    detail = dict(sections=[dict(id="1.1", points=[point])])
    marker = "<!--material:1.1:1:series-->"
    intro = "<h2>1.1 時間</h2><p>待ち時間の比較です。</p>"
    assert not practice_problems(detail, intro + marker + f"<p>{extra}</p>")
    assert any(
        "直後" in reason for reason in practice_problems(detail, intro + f"<p>{extra}</p>" + marker)
    )
    need = Interaction(
        mode="series", requirement="単位は分", unit="分", answer_order="ascending-first"
    )
    model = Explanation.model_validate(point)
    assert not satisfies(model, need)
    point["practice"]["answer_order"] = "ascending-first"
    model = Explanation.model_validate(point)
    assert satisfies(model, need) and not satisfies(model, need.model_copy(update={"unit": "秒"}))
    point.update(
        kinds=["svg"],
        svg=dict(labels=["空席の場合は案内", "満席の場合は待機"], description="正解は8分です。"),
    )
    errors = reader_errors(Explanation.model_validate(point), "")
    assert any("branches" in e for e in errors) and any("先出し" in e for e in errors)


@needs_tools("chromium")
def test_count_has_own_unit_and_reason_first(tmp_path):
    from evertome.generation.adapters.rendering.learning import probe
    from evertome.generation.application.site.lessons import insert
    from evertome.generation.domain.layout import BookPaths

    paths = BookPaths(tmp_path)
    p = sample()
    p["series"]["metrics"].append("count")
    p["series"]["targets"][1] = "count"
    p["trials"][1].update(
        question="観測値は何個？",
        options=["6", "5"],
        result="6",
        why="追加した値も一つと数えます。",
    )
    p["answer_order"] = "reason-first"
    point = dict(simulated.paper("待ち時間"), practice=p)
    detail = dict(quality_version=2, sections=[dict(id="1.1", points=[point])])
    html, errors = insert(
        paths, "ch01", detail, "<h2>1.1 時間</h2><p>待ち時間</p><!--material:1.1:1:series-->", None
    )
    assert not errors and "30分 を追加" in html and "6個 ／ 5個" in html
    page = paths.page_path("ch01")
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text('<meta charset="utf-8">' + html)
    report = probe(
        dict(page=str(page), assets=str(paths.stylesheet_path.parent), cases=quality.cases(detail))
    )
    assert not report["errors"], report
