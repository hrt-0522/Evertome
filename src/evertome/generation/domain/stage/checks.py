"""動く図を実際に動かして、設計の約束と照らす。"""

import re
from collections.abc import Sequence
from typing import Protocol

from evertome.generation.domain.stage.frames import Frame, StageRuns, extent, frames_of
from evertome.generation.domain.stage.program import SAFE, ProgramError
from evertome.generation.domain.stage.scene import VIEWS
from evertome.generation.domain.stage.spec import Stage

# ['a', 'b'] や {'a': 1} のような、Python の値の書き方
CODE_NOTATION = re.compile(r"[\[{(](?:'[^']*'|\"[^\"]*\")(?:[,:][^\])}]*)?[\])}]")
# 線がグラフの縦と横のどちらでもこの割合より短いと、隅の点にしか見えない
SMALLEST_CURVE = 0.1


class Question(Protocol):
    options: list[str]
    correct: int


def used_roles(result: StageRuns) -> set[str]:
    found = set()
    for run in result.runs:
        for frame in run:
            for view in frame["views"]:
                marks = view["mark"].values() if "mark" in view else ()
                found.update(marks)
                found.update(node[5] for node in view.get("nodes", []) if node[5])
    return found


def contains(text: str, value: str) -> bool:
    return bool(re.search(rf"(?<![0-9.]){re.escape(value)}(?![0-9]|\.[0-9])", text))


def answer_errors(spec: Stage, result: StageRuns, questions: Sequence[Question]) -> list[str]:
    errors = []
    for answer in spec.answers:
        where = f"answers の trial {answer.trial}"
        if answer.trial >= len(questions):
            errors.append(f"{where} に対応する practice の問いがない")
            continue
        run = result.at(answer.settings)
        if run is None:
            errors.append(f"{where} の settings がつまみの値にない")
            continue
        value = dict(run[-1]["values"]).get(answer.value)
        if value is None:
            errors.append(f"{where}：最後のコマの values に「{answer.value}」がない")
            continue
        question = questions[answer.trial]
        chosen = [i for i, option in enumerate(question.options) if contains(option, value)]
        if chosen != [question.correct]:
            errors.append(f"{where}：実際に動かした結果は「{value}」。正答の選択肢と合わない")
    return errors


def shown_early(spec: Stage, result: StageRuns) -> list[str]:
    """最初の表示か、最初の設定のまま進めた先に、問いの答えの値が出ていないか。"""
    first = result.at([c.values[c.start] for c in spec.controls])
    errors = []
    for answer in spec.answers:
        run = result.at(answer.settings)
        if run is None or not first:
            continue
        wanted = dict(run[-1]["values"]).get(answer.value)
        everywhere = {dict(other[0]["values"]).get(answer.value) for other in result.runs}
        if wanted is not None and (
            everywhere == {wanted}
            or (first is run and dict(first[0]["values"]).get(answer.value) == wanted)
        ):
            errors.append(
                f"問い {answer.trial} の答え「{answer.value} {wanted}」が、図の最初の表示に出ていて"
                "解く前に見える。start を問いと違う値にするか、その値は後のコマで出す"
            )
        elif wanted is not None and first is run and spec.controls:
            errors.append(
                f"問い {answer.trial} の条件が図の最初の設定と同じで、「次へ」で進めるだけで"
                "答えが出る。start を問いと違う値にする"
            )
    return errors


def code_notation(result: StageRuns) -> list[str]:
    """列や辞書を文にそのまま入れると、引用符とかっこのコードの書き方で読者に見える。"""
    for run in result.runs:
        for frame in run:
            if found := CODE_NOTATION.search(frame["note"]):
                return [
                    f"コマの説明にコードの書き方が出ている：{found[0]}。"
                    "「、」.join(列) などで読者の文にする"
                ]
    return []


def shrunk_curves(spec: Stage, result: StageRuns) -> list[str]:
    """共通の軸のせいで、線が隅の点にしか見えないつまみの値。"""
    found: dict[str, str] = {}
    for settings, run in zip(result.settings, result.runs, strict=True):
        charts: dict[str, list] = {}
        for frame in run:
            for view in frame["views"]:
                if view["kind"] == "chart" and any(len(line) > 1 for _, line in view["lines"]):
                    charts.setdefault(view["label"], []).append(view)
        for name, views in charts.items():
            left, low, right, high = views[0]["bounds"]
            sizes = [extent(view) for view in views]
            wide = max(box[2] for box in sizes) - min(box[0] for box in sizes)
            tall = max(box[3] for box in sizes) - min(box[1] for box in sizes)
            if wide < SMALLEST_CURVE * (right - left) and tall < SMALLEST_CURVE * (high - low):
                chosen = "・".join(
                    f"{c.label} {value}" for c, value in zip(spec.controls, settings, strict=True)
                )
                found.setdefault(name, chosen)
    return [
        f"グラフ「{name}」は {chosen} のとき、線が隅の点にしか見えない。chart に fit=True を付けて"
        "軸を値ごとに合わせるか、つまみの値の幅を狭める"
        for name, chosen in found.items()
    ]


def only_cuts_short(runs: list[list[Frame]]) -> bool:
    """どの値でも同じコマの列で、終わる所だけが違う。"""
    ordered = sorted(runs, key=len)
    return all(
        longer[: len(shorter)] == shorter
        for shorter, longer in zip(ordered, ordered[1:], strict=False)
    )


def stage_errors(spec: Stage, questions: Sequence[Question] = ()) -> list[str]:
    if clash := {c.name for c in spec.controls} & (SAFE.keys() | VIEWS.keys() | {"step"}):
        return ["つまみの名前が手順の関数と同じ：" + "、".join(sorted(clash))]
    try:
        result = frames_of(spec)
    except ProgramError as exc:
        return [str(exc)]
    errors = answer_errors(spec, result, questions)
    errors += shown_early(spec, result) + shrunk_curves(spec, result) + code_notation(result)
    legend = {item.role for item in spec.legend}
    if missing := used_roles(result) - legend:
        errors.append("legend に意味のない印：" + "、".join(sorted(missing)))
    if unused := legend - used_roles(result):
        errors.append("使っていない印が legend にある：" + "、".join(sorted(unused)))
    if len(result.runs) == 1 and len(result.runs[0]) == 1:
        errors.append("動くところがない。一手ずつのコマかつまみを足すか、図 svg にする")
    for i, control in enumerate(spec.controls):
        groups: dict[tuple, list] = {}
        for key, run in zip(result.settings, result.runs, strict=True):
            groups.setdefault((*key[:i], *key[i + 1 :]), []).append(run)
        if all(run == runs[0] for runs in groups.values() for run in runs):
            errors.append(f"つまみ「{control.label}」を動かしても何も変わらない")
        elif all(only_cuts_short(runs) for runs in groups.values()):
            errors.append(
                f"つまみ「{control.label}」は同じコマの列を途中で切るだけで、「次へ」と同じ。"
                "つまみを外すか、量を動かして見比べる図なら 1 つの値に 1 コマにする"
            )
    return errors
