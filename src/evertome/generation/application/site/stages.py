"""動く図を章のページに置く。コマは手順を動かして作り、読者の画面には描くデータだけを渡す。"""

import json
import re
from collections.abc import Iterable, Sequence
from html import escape
from typing import Any

from evertome.generation.domain.stage import Stage, StageAnswer, StageRuns, frames_of


def asked(trials: Iterable[Any]) -> list[str]:
    """問いごとに、答える前の読者に見せる文。"""
    return [
        " ".join(
            str(t.get(key, "") if isinstance(t, dict) else getattr(t, key))
            for key in ("condition", "question")
        )
        for t in trials
    ]


def states(text: str, value: str) -> bool:
    """その値が文に書いてあるか。17 の中の 7 は、7 と数えない。"""
    return bool(re.search(rf"(?<![\w.]){re.escape(value)}(?![\d.]*\d)", text, re.ASCII))


def picks_the_answer(answer: StageAnswer, result: StageRuns, question: str) -> bool:
    """答えがつまみの値そのものか。条件に合わせるボタンが、答えを選ぶボタンになる。

    問題文に書いてある値は、読者がもう知っている条件なので、たまたま答えと同じでも数えない。
    """
    run = result.at(answer.settings)
    found = dict(run[-1]["values"]).get(answer.value) if run else None
    return (
        found is not None
        and str(found) in map(str, answer.settings)
        and not states(question, str(found))
    )


def payload(spec: Stage, questions: Sequence[str] = ()) -> dict[str, Any]:
    """読者の画面に渡すデータ。手順のコードや答えの対応は入れない。"""
    texts = dict(enumerate(questions))
    result = frames_of(spec)
    return dict(
        controls=[
            dict(
                name=c.name,
                label=c.label,
                values=c.values,
                start=c.start,
                unit=c.unit,
                numeric=c.numeric,
            )
            for c in spec.controls
        ],
        legend=[[item.role, item.meaning] for item in spec.legend],
        presets=[
            [
                f"問{answer.trial + 1}の条件にする",
                [c.values.index(v) for c, v in zip(spec.controls, answer.settings, strict=True)],
            ]
            for answer in spec.answers
            if spec.controls and not picks_the_answer(answer, result, texts.get(answer.trial, ""))
        ],
        runs=result.runs,
    )


def described(frame: dict[str, Any]) -> str:
    """JavaScript なしと印刷で読む、1 コマの文章。"""
    parts = [frame["note"]]
    for view in frame["views"]:
        if view["kind"] == "row":
            parts.append(f"{view['label']}：{'、'.join(view['items']) or '空'}")
    parts += [f"{name}：{value}" for name, value in frame["values"]]
    return "　".join(parts)


def block(spec: Stage, anchor: str, questions: Sequence[str] = ()) -> str:
    data = payload(spec, questions)
    # script の中で終わりのタグやコメントに見えないようにする（JSON としては同じ値）
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    start = [c.values[c.start] for c in spec.controls]
    run = frames_of(spec).at(start) or []
    chosen = "、".join(f"{c.label} {v}{c.unit}" for c, v in zip(spec.controls, start, strict=True))
    steps = "".join(f"<li>{escape(described(frame))}</li>" for frame in run)
    return (
        f'<section class="stage" id="{anchor}" aria-label="{escape(spec.title)}">'
        f'<p class="stage-title">{escape(spec.title)}</p><p>{escape(spec.description)}</p>'
        '<div class="stage-live"></div>'
        f"<details><summary>手順を文章で読む{escape(f'（{chosen}）' if chosen else '')}</summary>"
        f"<ol>{steps}</ol></details>"
        f'<script type="application/json">{text}</script></section>'
    )


def cases(detail: dict[str, Any]) -> list[dict[str, Any]]:
    """実測する動く図。設計から作り直すので、ページの中身を正しいと決めつけない。"""
    found = []
    for section in detail.get("sections", []):
        for i, point in enumerate(section.get("points", []), 1):
            if isinstance(point, dict) and point.get("stage"):
                spec = Stage.model_validate(point["stage"])
                questions = asked((point.get("practice") or {}).get("trials", []))
                found.append(dict(id=anchor_of(section["id"], i), **payload(spec, questions)))
    return found


def anchor_of(section_id: str, index: int) -> str:
    return f"stage-{section_id.replace('.', '-')}-{index}"
