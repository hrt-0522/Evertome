"""動く図を実際に動かして、設計の約束と照らす。"""

import re
from collections.abc import Sequence
from typing import Protocol

from evertome.generation.domain.stage.frames import Frame, StageRuns, frames_of
from evertome.generation.domain.stage.program import SAFE, ProgramError
from evertome.generation.domain.stage.scene import VIEWS
from evertome.generation.domain.stage.spec import Stage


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
