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
    assert not build_site_from_sources(s)
    report = json.loads((s.paths.write_dir / "measurements/ch01.json").read_text())
    assert report["observations"]["learn-1-1-1"][-1]["observed"]["median"] == 4.5
    detail = s.plan.latest_design()["parts"][0]["chapters"][0]
    asset = s.paths.stylesheet_path.parent / "series.js"
    asset.write_text(asset.read_text().replace("mean: sum / count", "mean: sum"))
    assert any("再計算" in x for x in quality.measure(s.paths, "ch01", detail, s.renderer))
    asset.write_text("")
    assert quality.measure(s.paths, "ch01", detail, s.renderer)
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
