"""要件から本文・改稿まで。生成役の応答だけを差し替える。"""

import dataclasses

from book_fixtures import REQUIREMENTS
from tools import needs_tools

from evertome.common.files import write_json_atomic
from evertome.entrypoints import bootstrap, cli
from evertome.entrypoints.bootstrap import book_app, make_runner, open_book
from evertome.generation.adapters.rendering.browser import BrowserRenderer
from evertome.generation.application.app import REVISE_GRAPH, WRITE_GRAPH, respond
from evertome.generation.application.checks import machine_check
from evertome.generation.application.phases.plan import simulated
from evertome.generation.application.phases.write.simulated import chapter_in
from evertome.generation.application.revisions import check_candidates


def queue():
    first = dict(
        condition="毎分6人",
        question="1分後の列は？",
        options=["1人", "6人"],
        correct=0,
        result="1人残る",
        why="毎分5人を処理できる",
    )
    second = dict(
        first,
        condition="毎分8人",
        question="3分後の列は？",
        options=["3人", "9人"],
        correct=1,
        result="9人残る",
        why="毎分3人ずつ増える",
    )
    return dict(
        topic="窓口の待ち行列",
        goal="列の増加を予想する",
        motion=dict(change="なし", way="none", reason="二つの条件の結果を見比べれば分かる"),
        reason="入場と受付を比べる",
        fallback="毎分6人が来て5人を受け付けると1人ずつ増えます。",
        kinds=["svg"],
        svg=dict(labels=["入場", "受付"], description="入場してから受付へ"),
        practice=dict(
            mode="compare",
            anchor="受付能力",
            misconception="待ち時間はいつも一定",
            action="人数を切り替える",
            observe="列の長さ",
            trials=[first, second],
        ),
    )


@needs_tools("chromium", "tailwind")
async def test_requirements_to_checked_practice_and_repair(book, run_plan, monkeypatch):
    # Keep real rendering and machine checks, including the generated CSS and figure.
    monkeypatch.setattr(
        bootstrap, "BrowserRenderer", lambda **kwargs: BrowserRenderer(offline=True)
    )
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, {"name": "受付"})
    s.intake.commit(
        dict(REQUIREMENTS, title="窓口の設計", audience="受付担当者", goals=["待ち行列を予測する"])
    )
    visits = []

    def plan(options, prompt, services):
        schema = options.output_format["schema"]["title"]
        if schema == "PlanReview":
            assert "待ち時間はいつも一定" in prompt
            return dict(errors=[], summary="比較できる")
        data = simulated.respond(options, prompt, services)
        if schema == "Outline":
            data["parts"] = data["parts"][:1]
            data["parts"][0]["chapters"] = data["parts"][0]["chapters"][:1]
        if schema == "PartDetail" and data["part_id"] == "p1":
            assert "受付担当者" in prompt and "待ち行列を予測する" in prompt
            visits.append(prompt)
            point = queue()
            if len(visits) == 1:
                point["practice"]["mode"] = "unsupported"
            data["chapters"][0]["sections"][0]["points"] = [point]
        return data

    assert (await run_plan(book, plan)).outcome == "planned"
    assert len(visits) == 2 and "未対応" in visits[-1]
    marker = "<!--material:1.1:1:compare-->"
    draft = s.paths.draft_path("ch01")
    calls = []
    measurement = s.paths.write_dir / "measurements/ch01.json"
    probes = []

    def trial(expected):
        old = measurement.read_bytes() if measurement.exists() else None
        assert cli.chapter(book, "ch01") == expected
        probes.append((old, measurement.read_bytes() if measurement.exists() else None))

    def agent(options, prompt, services):
        schema = options.output_format["schema"]["title"]
        result = respond(options, prompt, services)
        if schema == "WriterReport" and chapter_in(prompt) == "ch01":
            assert "受付能力" in prompt and "受付担当者" in prompt
            calls.append(prompt)
            trial(0)
            if len(calls) == 1:
                draft.write_text(draft.read_text().replace(marker, ""))
                trial(1)
        if schema in ("ContentReview", "RevisionContentReview") and "## 操作実測と査読" in prompt:
            if measurement.exists():
                assert "chromium" in prompt
            result["learning_checks"] = [
                dict(
                    chapter="ch01",
                    id="learn-1-1-1",
                    anchor="受付能力",
                    diagnosis="受付可能数の見落とし",
                    transfer="毎分の増加を経過時間に応じて積算する",
                )
            ]
        if schema == "RevisionFixerReport":
            assert "受付能力" in prompt
            trial(1)
            draft.write_text(draft.read_text().replace("<!--material:1.1:1:chain-->", marker))
            trial(0)
        return result

    async def run(graph):
        app = dataclasses.replace(book_app(book, graph), simulation_responder=agent)
        return await make_runner(app, simulate=True, simulate_step=0).start(graph, {})

    assert (await run(WRITE_GRAPH)).outcome == "written"
    assert probes == [(None, None)] * 3
    assert measurement.exists()
    assert len(calls) == 2 and marker in calls[-1] and "1回" in calls[-1]
    assert s.chapter_rounds.round_file("ch01", 1, 1, "practice")["problems"]
    assert not s.chapter_rounds.round_file("ch01", 1, 2, "practice")["problems"]
    assert machine_check(s, "ch01") == []
    assert (s.paths.images_dir / "fig-01-01_figure-1.png").read_bytes().startswith(b"\x89PNG")
    page = s.paths.page_path("ch01").read_text()
    assert 'data-inline="compare"' in page and "9人残る" in page and "lesson-diagram" in page
    draft.write_text(draft.read_text().replace(marker, "<!--material:1.1:1:chain-->"))
    assert any("compare" in c[1] for c in check_candidates(s))
    write_json_atomic(s.paths.finish_state_path, {"status": "completed"})
    assert (await run(REVISE_GRAPH)).outcome == "fixed"
    assert len(probes) == 5 and all(before == after for before, after in probes)
    assert marker in draft.read_text() and not check_candidates(s)
    from evertome.common.files import read_json
    from evertome.entrypoints.verify_learning import calls as trace_calls
    from evertome.entrypoints.verify_learning import final_evidence

    verdict = read_json(s.paths.write_dir / "accepted/ch01.json")
    assert verdict["revision"]
    assert final_evidence(
        "ch01", verdict, trace_calls(book), {i.id: i.pages for i in s.revisions.items()}
    )
    assert not machine_check(s, "ch01")


async def test_unavailable_practice_falls_back_after_plan_limit(book, run_plan):
    from evertome.generation.application.feedback import findings
    from evertome.generation.application.phases.plan.nodes import MAX_ROUNDS

    calls = []

    def plan(options, prompt, services):
        data = simulated.respond(options, prompt, services)
        if options.output_format["schema"]["title"] == "PartDetail" and data["part_id"] == "p1":
            calls.append(prompt)
            point = queue()
            point["practice"]["mode"] = "camera"
            data["chapters"][0]["sections"][0]["points"] = [point]
        return data

    assert (await run_plan(book, plan)).outcome == "planned"
    s = open_book(book)
    design = s.plan.latest_design()
    assert len(calls) == MAX_ROUNDS and "未対応" in design["unresolved"][0]["problem"]
    point = design["parts"][0]["chapters"][0]["sections"][0]["points"][0]
    assert point["practice"]["mode"] == "paper"
    assert point["practice"]["trials"][1]["result"] == "9人残る"
    assert any(f.category == "gap" and f.need == "camera" for _, f in findings(s))


def test_control_values_match_labels_and_transfer():
    from evertome.generation.domain.design import Practice, practice_errors

    data = queue()["practice"]
    data["mode"] = "paths"
    first, second = data["trials"]
    first.update(condition="η = 0.20", values=[3, 10])
    second.update(condition="η = 0.21", values=[4, 10])
    assert not practice_errors(Practice.model_validate(data))
    second["values"] = [3, 10]
    issues = practice_errors(Practice.model_validate(data))
    assert any("別条件" in issue for issue in issues)
    assert any("不一致" in issue for issue in issues)
    second["values"] = [5, 10]
    assert "操作範囲" in practice_errors(Practice.model_validate(data))[0]


@needs_tools("chromium", "tailwind")
async def test_listing_graph_runs_and_rechecks_real_output(book, run_plan, monkeypatch):
    """EVERTOME_LAB_RUNTIME points to a verified local lab-v1. No browser doubles."""
    import os

    import pytest

    from evertome.generation.application.site.rebuild import build_site_from_sources

    if not os.environ.get("EVERTOME_LAB_RUNTIME"):
        pytest.skip("requires the staged lab-v1 directory")
    monkeypatch.setattr(
        bootstrap, "BrowserRenderer", lambda **kwargs: BrowserRenderer(offline=True)
    )
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, {"name": "在庫管理"})
    s.intake.commit(dict(REQUIREMENTS, title="在庫計算", audience="書店員", goals=["残数を予測"]))
    plans = []

    def plan(options, prompt, services):
        schema = options.output_format["schema"]["title"]
        if schema == "PlanReview":
            return dict(errors=[], summary="入荷を確認")
        data = simulated.respond(options, prompt, services)
        if schema == "Outline":
            data["parts"] = data["parts"][:1]
            data["parts"][0]["chapters"] = data["parts"][0]["chapters"][:1]
        if schema == "PartDetail":
            plans.append(prompt)
            chapter = data["chapters"][0]
            chapter["code"] = [dict(id="code-01-1", title="在庫", purpose="残数を予測")]
            if len(plans) > 1:
                chapter["listings"] = [dict(file="stock.py", stdout="7", figures=[])]
        return data

    assert (await run_plan(book, plan)).outcome == "planned"
    assert len(plans) == 2 and "listings がない" in plans[1]
    draft = s.paths.draft_path("ch01")
    directory = s.paths.code_dir / "ch01"
    file = directory / "stock.py"
    calls = []

    def agent(options, prompt, services):
        schema = options.output_format["schema"]["title"]
        result = respond(options, prompt, services)
        if schema == "WriterReport" and chapter_in(prompt) == "ch01":
            assert "stock.py" in prompt and "書店員" in prompt
            calls.append(prompt)
            source = "print(13 + 0.1 + 0.2)" if len(calls) == 1 else "print(10 - 3)"
            directory.mkdir(exist_ok=True, parents=True)
            file.write_text(source + "\n")
            (directory / "RUN_LOG.md").write_text("在庫から販売分を引く。")
            draft.write_text(
                draft.read_text() + f"<p>残数（stock.py）</p><pre><code>{source}</code></pre>"
            )
        if schema == "RevisionFixerReport":
            file.write_text("print(10 - 3)\n")
        return result

    async def run(graph):
        app = dataclasses.replace(book_app(book, graph), simulation_responder=agent)
        return await make_runner(app, simulate=True, simulate_step=0).start(graph, {})

    assert (await run(WRITE_GRAPH)).outcome == "written"
    assert len(calls) == 2 and "実測 13.299999999999999" in calls[-1]
    assert "浮動小数点" in calls[-1]
    assert "実測 13" in str(s.chapter_rounds.round_file("ch01", 1, 2, "practice")["resolved"])
    assert 'id="run-stock-py"' in s.paths.page_path("ch01").read_text()
    file.write_text("print(8)\n")
    assert any("stock.py" in c[1] for c in check_candidates(s))
    assert any("stock.py" in e for e in build_site_from_sources(s))
    write_json_atomic(s.paths.finish_state_path, {"status": "completed"})
    assert (await run(REVISE_GRAPH)).outcome == "fixed"
    assert not check_candidates(s)
    assert not build_site_from_sources(s)
    assert (s.paths.build_dir / "assets/lab-worker.js").exists()
    assert not list(s.paths.build_dir.rglob("*.wasm"))


async def test_detail_union_feedback_is_private_scoped_and_cleared(book, run_plan):
    s = open_book(book)
    s.intake.commit(REQUIREMENTS)
    attempts = []

    def plan(options, prompt, services):
        # 落ちた出力は、書いた役の次の試行だけに返す。直し方の文と、ほかの役には出さない（ADR 0120）
        reason, _, previous = prompt.partition("前回のあなたの出力は次のとおり")
        assert "DO_NOT_ECHO" not in reason
        data = simulated.respond(options, prompt, services)
        if options.output_format["schema"]["title"] == "PartDetail" and data["part_id"] == "p1":
            assert ("DO_NOT_ECHO" in previous) == (len(attempts) == 1)
            attempts.append(prompt)
            if len(attempts) == 1:
                from copy import deepcopy

                sections = data["chapters"][0]["sections"]
                while len(sections) < 3:
                    sections.append(deepcopy(sections[0]))
                for i in [0, 2]:
                    point = queue()
                    point["findings"] = [
                        dict(
                            topic="DO_NOT_ECHO",
                            goal="DO_NOT_ECHO",
                            kind="svg",
                            category="gap",
                            need="X",
                            template="none",
                            attempted="X",
                            fallback="X",
                        )
                    ]
                    sections[i]["points"] = [point]
                sections[1]["points"] = [dict(queue(), DO_NOT_ECHO="DO_NOT_ECHO")]
        else:
            assert "直近の出力の修正指示" not in prompt and not previous
        return data

    state = await run_plan(book, plan)
    assert state.outcome == "planned" and len(attempts) == 2
    hint = attempts[1].split("直近の出力の修正指示")[-1].split("\n前回のあなたの出力")[0]
    for i in [0, 2]:
        assert f"chapters[0].sections[{i}].points[0]" in hint
    assert "不足の記録と説明の項目・目標が不一致" in hint and "完全一致" in hint
    assert "文字列で指定" not in hint
    from evertome.entrypoints.verify_learning import calls

    failures = [a for a in calls(book) if a["validation"]]
    assert len(failures) == 1 and failures[0]["role"] == "planner_detail"
    assert failures[0]["validation"] == hint.splitlines()[-1]
    assert "DO_NOT_ECHO" not in failures[0]["validation"]


async def test_planner_repairs_editor_notes_before_writing(book, run_plan):
    prompts = []

    def agent(options, prompt, services):
        schema = options.output_format["schema"]["title"]
        if schema == "PlanReview":
            return dict(errors=[], summary="確認済み")
        data = simulated.respond(options, prompt, services)
        if schema == "PartDetail" and data["part_id"] == "p2":
            prompts.append(prompt)
            if len(prompts) == 1:
                point = data["chapters"][0]["sections"][0]["points"][0]
                point["fallback"] = "JSがなくても答え（計算過程と数値）をdetailsの中だけに書く"
        return data

    assert (await run_plan(book, agent)).outcome == "planned"
    assert len(prompts) == 2 and "読者向け" in prompts[1]
    assert not open_book(book).plan.latest_design()["unresolved"]


async def test_readers_style_and_illustration_are_repaired_in_plan(book, run_plan):
    visits = []

    def agent(options, prompt, services):
        schema = options.output_format["schema"]["title"]
        if schema == "PlanReview":
            return dict(errors=[], improvements=["別の順序も好みです"], summary="合格")
        data = simulated.respond(options, prompt, services)
        if schema == "PartDetail" and data["part_id"] == "p1":
            visits.append(prompt)
            point = data["chapters"][0]["sections"][0]["points"][0]
            point["kinds"] = ["svg"]
            point["svg"] = dict(labels=["入口", "出口"], description="入口から出口に進みます。")
            if len(visits) == 1:
                point["svg"]["description"] = "入口と出口の関係を図示すること"
                point["practice"]["trials"][0]["why"] = "条件によって結果が変わる。"
        return data

    assert (await run_plan(book, agent)).outcome == "planned"
    assert len(visits) == 2
    assert "svg.description" in visits[1] and "trials[0].why" in visits[1]
    assert not open_book(book).plan.latest_design()["unresolved"]


def test_style_is_a_requirement_not_a_default_or_preference():
    from evertome.generation.domain.design import Explanation, reader_errors

    point = Explanation.model_validate(queue())
    point.practice.trials[0].why = "到着率が処理能力を上回る。"
    assert not reader_errors(point, "")
    assert any("trials[0].why" in e for e in reader_errors(point, "です・ます調"))
    point.practice.trials[0].why = "到着率が処理能力を上回ります。"
    assert not reader_errors(point, "です・ます調")
    assert reader_errors(point, "常体")


async def test_authoring_note_exhaustion_never_goes_to_writer(book, run_plan):
    from evertome.generation.application.phases.plan.nodes import MAX_ROUNDS

    attempts = []

    def agent(options, prompt, services):
        data = simulated.respond(options, prompt, services)
        if options.output_format["schema"]["title"] == "PartDetail" and data["part_id"] == "p1":
            attempts.append(prompt)
            data["chapters"][0]["sections"][0]["points"][0]["fallback"] = "解答はdetailsに入れる"
        return data

    assert (await run_plan(book, agent)).outcome == "planned"
    assert len(attempts) == MAX_ROUNDS
    assert "【設計】" in open_book(book).plan.latest_design()["unresolved"][0]["problem"]

    def forbidden(options, prompt, services):
        assert chapter_in(prompt) != "ch01", "固定された設計を執筆役では直せない"
        return respond(options, prompt, services)

    app = dataclasses.replace(book_app(book, WRITE_GRAPH), simulation_responder=forbidden)
    result = await make_runner(app, simulate=True, simulate_step=0).start(WRITE_GRAPH, {})
    assert result.outcome == "set_aside"
    chapter = open_book(book).progress.progress().find("ch01")
    assert chapter.attempts == 0 and "fallback" in chapter.note


def test_prediction_hint_cannot_copy_the_answer_or_identify_a_choice():
    from evertome.generation.domain.design import Explanation, reader_errors

    point = Explanation.model_validate(queue())
    trial = point.practice.trials[0]
    point.practice.observe = trial.why
    assert any("先出し" in e for e in reader_errors(point, ""))
    point.practice.observe = "待ち行列の長さ"
    trial.question = "正解はどれですか？"
    assert not reader_errors(point, "")
    trial.question += "（答えは1人）"
    assert any("先出し" in e for e in reader_errors(point, ""))


async def test_plan_repairs_order_and_layout_before_writing(book, run_plan):
    visits = []

    def plan(options, prompt, services):
        data = simulated.respond(options, prompt, services)
        schema = options.output_format["schema"]["title"]
        if schema == "Outline":
            data["parts"][0]["chapters"][0]["interactions"] = [
                dict(
                    requirement="図で場合分けを見てから受付の差を紙で計算し、途中式から結論を確認",
                    mode="paper",
                    figure_position="before",
                    layout="branch",
                    answer_order="reason-first",
                )
            ]
        if schema == "PartDetail" and data["part_id"] == "p1":
            visits.append(prompt)
            point = queue()
            point["practice"]["mode"] = "paper"
            if len(visits) > 1:
                point["svg"].update(
                    position="before", branches=["空きがあれば案内", "満席なら待機"]
                )
                point["practice"]["answer_order"] = "reason-first"
            data["chapters"][0]["sections"][0]["points"] = [point]
        return data

    assert (await run_plan(book, plan)).outcome == "planned"
    assert len(visits) == 2
    assert all(
        k in visits[-1]
        for k in ("figure_position=before", "layout=branch", "answer_order=reason-first")
    )
    design = open_book(book).plan.latest_design()
    assert not design["unresolved"]
    point = design["parts"][0]["chapters"][0]["sections"][0]["points"][0]
    assert (
        point["svg"]["position"] == "before" and point["practice"]["answer_order"] == "reason-first"
    )


def test_parallel_conditions_need_a_shared_decision():
    from evertome.generation.domain.design import Explanation, reader_errors

    point = Explanation.model_validate(queue())

    def flagged(*labels):
        point.svg.labels = list(labels)
        return any("branches" in e for e in reader_errors(point, ""))

    assert flagged("個数を調べる", "個数が奇数なら、中央を取る", "個数が偶数なら、中央二つを平均")
    assert flagged("信号が赤なら、停止", "信号が青なら、進む")
    assert not flagged("個数が奇数なら、中央を取る", "答えを記す")
    assert not flagged("初めてなら、例を読む", "慣れているなら、先へ進む")
    assert not flagged("箱が空なら、補充", "ふたが開いているなら、閉める")
    assert not flagged("値が正なら、倍にする", "値が正なら、記録")
    assert not flagged("値が負なら、符号を変える", "次に値が正なら、計算する")
    assert not flagged("値が空の場合は入力", "次に値が不正の場合は修正")
    assert not flagged("図が必要なら、確認", "表が必要なら、確認")
    assert not flagged("あなたが初心者なら、最初から読む", "あなたが経験者なら、飛ばす")
    assert not flagged("点が並ぶようにならべる", "点が重ならないよう調整")


def test_figure_order_without_explicit_fields():
    from evertome.generation.domain.design import Explanation, Outline, check_outline, reader_errors

    data = simulated.outline("")
    point = Explanation.model_validate(queue())
    point.practice.mode = "paper"
    for text, expected in [
        ("図の手順を上から順に紙に書きながら進めます", True),
        ("手順の図のあとに、別の条件で解く紙上の問題を置く", True),
        ("図の後に演習を置く", True),
        ("図のあとは参考文献です。次章は紙上の問題から始めます", False),
        ("図のあとに演習を置くなら、余白を設ける", False),
        ("図のあとに演習を置かない", False),
        ("図の手順を紙に書くなら、余白を残しましょう", False),
        ("紙上の問題を解いたあとに手順の図で確認する", False),
    ]:
        data["parts"][0]["chapters"][0]["interactions"] = [dict(mode="paper", requirement=text)]
        errors = check_outline(Outline.model_validate(data))
        assert any("figure_position=before" in e for e in errors) == expected, text
        point.practice.action = text
        assert any("svg.position" in e for e in reader_errors(point, "")) == expected, text


async def test_implicit_diagram_constraints_return_to_detail(book, run_plan):
    visits = []

    def plan(options, prompt, services):
        data = simulated.respond(options, prompt, services)
        if options.output_format["schema"]["title"] == "PartDetail" and data["part_id"] == "p1":
            visits.append(prompt)
            point = queue()
            point["practice"].update(
                mode="paper", action="図の手順を上から順に紙に書きながら進めます"
            )
            labels = ["人数を調べる", "人数が定員未満なら、案内", "人数が定員以上なら、待機"]
            if len(visits) == 1:
                point["svg"]["labels"] = labels
            else:
                point["svg"].update(position="before", labels=labels[:1], branches=labels[1:])
            data["chapters"][0]["sections"][0]["points"] = [point]
        return data

    assert (await run_plan(book, plan)).outcome == "planned"
    assert len(visits) == 2 and "branches" in visits[-1] and "svg.position" in visits[-1]
    assert not open_book(book).plan.latest_design()["unresolved"]


def test_same_question_under_another_condition_is_not_a_repetition():
    from evertome.generation.domain.design import Practice, practice_errors

    data = queue()["practice"]
    first, second = data["trials"]
    second["question"] = first["question"]
    assert practice_errors(Practice.model_validate(data)) == []
    second["condition"] = first["condition"]
    assert any("繰り返さず" in e for e in practice_errors(Practice.model_validate(data)))


async def test_a_broken_picture_is_returned_with_its_own_fix(book, run_plan):
    from stage_examples import BINARY_SEARCH

    prompts = []

    def plan(options, prompt, services):
        data = simulated.respond(options, prompt, services)
        if data.get("part_id") == "p1":
            prompts.append(prompt)
            point = data["chapters"][0]["sections"][0]["points"][0]
            point["motion"].update(way="steps", change="範囲が減る")
            point["kinds"] = ["stage"]
            source = BINARY_SEARCH["source"]
            point["stage"] = dict(BINARY_SEARCH, source=source if prompts[1:] else "step(1 / 0)")
        return data

    assert (await run_plan(book, plan)).outcome == "planned"
    returned = prompts[1].split("## 直すこと")[1]
    assert "【動く図】" in returned and "stage の source" in returned
    assert "紙上演習を使う" not in returned
