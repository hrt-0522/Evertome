"""動く図：手順を本当に動かした結果だけがコマになること、危ない手順が止まること。"""

import copy
import itertools
import math
from types import SimpleNamespace

import pytest
from stage_examples import BINARY_SEARCH, EXAMPLES, INSERTION_SORT, PARABOLA, SEARCH_TREE

from evertome.generation.domain.stage import ProgramError, Stage, frames_of, stage_errors


def stage(source, controls=(), legend=(), **extra):
    return Stage(
        title="例",
        description="動きを見る",
        source=source,
        controls=controls,
        legend=legend,
        **extra,
    )


def question(options, correct):
    return SimpleNamespace(options=options, correct=correct)


@pytest.mark.parametrize("name", EXAMPLES)
def test_one_component_covers_unrelated_subjects(name):
    assert stage_errors(Stage.model_validate(EXAMPLES[name])) == []


def test_sort_frames_come_from_the_real_run():
    result = frames_of(Stage.model_validate(INSERTION_SORT))
    assert len(result.runs) == 9
    for (n, order), run in zip(result.settings, result.runs, strict=True):
        last = run[-1]["views"][0]
        assert last["items"] == [str(i) for i in range(1, n + 1)]
        expected = {"整列済み": n - 1, "逆順": n * (n - 1) // 2}
        if order in expected:
            assert run[-1]["values"] == [["比較の回数", str(expected[order])]]


def test_frames_keep_the_past_when_the_list_changes():
    result = frames_of(
        stage("a = [1]\nstep('前', row('列', a))\na.append(2)\nstep('後', row('列', a))")
    )
    assert [f["views"][0]["items"] for f in result.runs[0]] == [["1"], ["1", "2"]]


def test_axes_are_shared_between_settings():
    result = frames_of(Stage.model_validate(PARABOLA))
    assert {tuple(run[0]["views"][0]["bounds"]) for run in result.runs} == {(-3, -18, 3, 18)}


def test_nodes_never_overlap_and_left_right_is_kept():
    for name in ("search_tree", "breadth_first", "linked_list"):
        for run in frames_of(Stage.model_validate(EXAMPLES[name])).runs:
            for view in (v for f in run for v in f["views"] if v["kind"] == "net"):
                for a, b in itertools.combinations(view["nodes"], 2):
                    assert abs(a[2] - b[2]) >= a[4] + b[4] or abs(a[3] - b[3]) >= 34, (name, a, b)
    run = frames_of(Stage.model_validate(SEARCH_TREE)).runs[0]
    x = {node[0]: node[2] for node in run[-1]["views"][0]["nodes"]}
    assert x["20"] < x["30"] < x["35"] < x["40"] < x["50"] < x["60"] < x["70"] < x["80"]


@pytest.mark.parametrize(
    "source",
    [
        "import os",
        "().__class__",
        "[].__class__.__bases__",
        "__builtins__",
        "open('/etc/passwd')",
        "eval('1')",
        "getattr([], 'append')",
        "'{0.__class__}'.format(1)",
        "class A: pass",
        "try:\n    1\nexcept:\n    pass",
        "def __call(*a): pass",
        "lambda __tick: 1",
        "f'{1:>999999999}'",
        "f'{1:{9}}'",
        "'%999999999d' % 1",
        "print(1)",
        "(i for i in []).gi_frame",
    ],
)
def test_forbidden_programs_are_refused(source):
    with pytest.raises(ProgramError):
        frames_of(stage(source))


@pytest.mark.parametrize(
    "source",
    [
        "while True: pass",
        "while True:\n    continue",
        "def f(): return f()\nf()",
        "f = lambda n: [f(n), f(n)]\nf(1)",
        "[0 for i in range(100000) for j in range(100000)]",
        "9 ** 9 ** 9",
        "1 << 99999999",
        "[0] * 999999999",
        "'a' * 999999999",
        "a = [0]\nfor i in range(99): a.extend(a)",
        "a = [0]\nfor i in range(99): a += a",
        "a = 'x'\nfor i in range(99): a = a + a",
        "a = 'x' * 4000\nb = a.join([a] * 4000)",
        "a = [0]\nfor i in range(99): a = [a, a]\nstr(a)",
        "a = [0]\nb = [0]\nfor i in range(99):\n    a = [a, a]\n    b = [b, b]\na == b",
        "x = 3\nwhile True: x *= x",
        "list(range(10 ** 9))",
        "for i in range(500): step('同じ', row('列', [1]))",
    ],
)
def test_endless_or_huge_programs_stop(source):
    with pytest.raises(ProgramError):
        frames_of(stage(source))


def test_errors_name_the_line():
    with pytest.raises(ProgramError, match="2 行目：IndexError"):
        frames_of(stage("a = [1]\na[3]\n"))


def test_augmented_assignment_changes_the_same_list():
    source = (
        "a = [1]\nb = a\nb += [2]\ns = {1}\nt = s\nt |= {2}\n"
        "step('列', row('a', a), row('s', sorted(s)))"
    )
    views = frames_of(stage(source)).runs[0][0]["views"]
    assert views[0]["items"] == views[1]["items"] == ["1", "2"]


@pytest.mark.parametrize(
    "call",
    [
        "row('列', [1], mark={3: 'now'})",
        "row('列', [1], mark={0: 'red'})",
        "row('列', [1], at={'左': 5})",
        "row('列', [-1], bars=True)",
        "row('列', range(99))",
        "tree('木', {1: 1, 2: 2}, {1: [2], 2: [1]})",
        "tree('木', {1: 1}, {1: [2]})",
        "network('線', {1: 1}, [(1, 2)])",
        "network('線', {1: 1, 2: 2}, [], place={1: (0, 0), 2: (0, 0)})",
        "table('表', [[1, 2], [3]])",
        "chart('線', {'y': [(0, inf)]})",
        "{'kind': 'row'}",
    ],
)
def test_wrong_views_are_explained(call):
    with pytest.raises(ProgramError):
        frames_of(stage(f"step('図', {call})"))


def test_answer_is_compared_with_the_actual_run():
    spec = copy.deepcopy(BINARY_SEARCH)
    spec["answers"] = [dict(trial=0, settings=[3], value="比較の回数")]
    spec["controls"][0]["start"] = 1  # 問いと違う値から始める
    spec = Stage.model_validate(spec)
    assert stage_errors(spec, [question(["2 回", "3 回"], 0)]) == []
    assert "「2」" in stage_errors(spec, [question(["2 回", "3 回"], 1)])[0]
    assert stage_errors(spec, [question(["12 回", "3 回"], 0)])
    assert stage_errors(spec, [])


def test_decorative_controls_and_still_pictures_are_refused():
    control = dict(name="n", label="数", values=[1, 2])
    still = "step('図', row('列', [1]))"
    assert "動かしても何も変わらない" in stage_errors(stage(still, [control]))[0]
    assert "動くところがない" in stage_errors(stage(still))[0]


def test_legend_matches_the_marks():
    source = "step('一', row('列', [1], mark={0: 'now'}))\nstep('二', row('列', [2]))"
    assert "legend" in stage_errors(stage(source))[0]
    assert stage_errors(stage(source, legend=[dict(role="now", meaning="注目")])) == []
    assert (
        "使っていない"
        in stage_errors(
            stage(
                source.replace("now", "new"),
                legend=[dict(role="new", meaning="新しい"), dict(role="off", meaning="対象外")],
            )
        )[0]
    )


def test_control_limits():
    for values in ([1, "a"], [1, 1], [math.inf, 1]):
        with pytest.raises(ValueError):
            stage("step('a', row('b', [1]))", [dict(name="n", label="数", values=values)])
    assert (
        "同じ"
        in stage_errors(
            stage("step('a', row('b', [1]))", [dict(name="row", label="数", values=[1, 2])])
        )[0]
    )


def test_numbers_are_put_in_order_without_moving_the_first_choice():
    control = dict(name="n", label="数", values=[8, 5, 1, 9], start=1)
    fixed = stage("step('a', row('b', [n]))", [control]).controls[0]
    assert (fixed.values, fixed.values[fixed.start]) == ([1, 5, 8, 9], 5)
    words = dict(control, values=["逆順", "整列済み"], start=0)
    assert stage("step(n, row('b', [1]))", [words]).controls[0].values == ["逆順", "整列済み"]


def test_controls_that_only_cut_the_same_frames_short_are_refused():
    control = dict(name="limit", label="最後の値", values=[1, 2, 3])
    cut = "for i in range(limit): step(f'{i} を足す', row('列', list(range(i + 1))))"
    assert "途中で切るだけ" in stage_errors(stage(cut, [control]))[0]
    assert stage_errors(stage(cut + "\nstep(f'合計 {limit}', row('列', [limit]))", [control])) == []
    single = "step(f'{limit} のとき', row('列', list(range(limit))))"
    assert stage_errors(stage(single, [control])) == []
    other = dict(name="base", label="始め", values=[0, 5])
    both = "for i in range(limit): step(f'{base + i} を足す', row('列', [base + i]))"
    problems = stage_errors(stage(both, [control, other]))
    assert len(problems) == 1 and "最後の値" in problems[0]


GROWTH = """
points = [(x * n / 20, (x * n / 20) ** 2) for x in range(21)]
step(f"n = {n} まで", chart("伸び方", {"n²": points}, x="n"FIT))
"""


def test_curves_shrunk_to_a_corner_are_sent_back():
    control = dict(name="n", label="入力の大きさ", values=[10, 200, 1000], start=1)
    (problem,) = stage_errors(stage(GROWTH.replace("FIT", ""), [control]))
    assert "伸び方" in problem and "入力の大きさ 10" in problem and "fit=True" in problem
    fitted = stage(GROWTH.replace("FIT", ", fit=True"), [control])
    assert stage_errors(fitted) == []
    bounds = [run[0]["views"][0]["bounds"] for run in frames_of(fitted).runs]
    assert bounds == [[0, 0, 10, 100], [0, 0, 200, 40000], [0, 0, 1000, 1000000]]


def test_axis_of_a_fitted_chart_does_not_move_while_stepping():
    source = "for i in (1, 5): step(f'{i}', chart('線', {'y': [(0, 0), (i, i)]}, fit=True))"
    assert [f["views"][0]["bounds"] for f in frames_of(stage(source)).runs[0]] == [[0, 0, 5, 5]] * 2


def test_answer_shown_before_the_question_is_sent_back():
    control = dict(name="n", label="数", values=[2, 3])
    source = "step(f'{n} 個', row('列', list(range(n))), values={'倍率': 4, '個数': n})"
    answers = [dict(trial=0, settings=[3], value="倍率")]
    spec = stage(source, [control], answers=answers)
    (problem,) = stage_errors(spec, [question(["2 倍", "4 倍"], 1)])
    assert "倍率" in problem and "解く前" in problem
    hidden = "step('はじめ', row('列', []))\n" + source
    assert stage_errors(stage(hidden, [control], answers=answers), [question(["2", "4"], 1)]) == []


def test_picture_keeps_its_size_while_stepping():
    source = """
step("一", row("列", [1, 2], at={"左": 0}), network("図", {"a": "a"}, []))
step("二", row("列", [1, 2], at={"左": 0, "右": 0}), network("図", {"a": "a", "b": "b"}, []))
"""
    frames = frames_of(stage(source)).runs[0]
    assert [f["views"][0]["tags"] for f in frames] == [2, 2]
    assert frames[0]["views"][1]["box"] == frames[1]["views"][1]["box"]


def test_numbers_under_a_row_can_be_left_out():
    source = """
step("一", row("足す数", [1, 2], numbers=False), row("列", [1, 2]))
step("二", row("列", [3]))
"""
    views = frames_of(stage(source)).runs[0][0]["views"]
    assert [v["numbers"] for v in views] == [False, True]


def test_code_notation_in_a_note_is_sent_back():
    source = "step(f'{NAMES} を調べる', row('列', [1]))\nstep('終わり', row('列', [2]))"
    (problem,) = stage_errors(stage(source.replace("NAMES", "list('ab')")))
    assert "コードの書き方" in problem and "['a', 'b']" in problem
    assert stage_errors(stage(source.replace("NAMES", "'、'.join(list('ab'))"))) == []
    assert stage_errors(stage(source.replace("NAMES", "'a[0]'"))) == []


def test_starting_at_the_question_is_sent_back():
    """最初の設定のまま「次へ」を押すだけで、答えにたどり着かせない。"""
    source = "step('はじめ', row('列', []))\nstep('並べる', row('列', [1] * n), values={'個数': n})"
    control = dict(name="n", label="数", values=[2, 3])
    ask = [question(["2", "3"], 0)]
    starting = stage(source, [control], answers=[dict(trial=0, settings=[2], value="個数")])
    (problem,) = stage_errors(starting, ask)
    assert "start" in problem and "進めるだけ" in problem
    moved = stage(source, [dict(control, start=1)], answers=starting.model_dump()["answers"])
    assert stage_errors(moved, ask) == []
