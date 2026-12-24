"""読者に見える説明・図の整合と解答の先出し。"""

import re

from evertome.generation.domain.line_contract import LEGEND, display_conflict
from evertome.generation.domain.series import (
    NumberLine,
    line_needs,
)

from .materials import Explanation, Practice, Trial
from .practice import supports_marks
from .wording import diagram_instruction, editorial, figure_first, instruction, parallel_conditions


def reader_errors(point: Explanation, style: str, uses_line: bool = False) -> list[str]:
    """文体を明示した本だけ、説明文の明らかな終止形を検査。ラベルや数式は対象外。"""
    texts = {"fallback": point.fallback}
    errors = []
    if editorial(point.fallback):
        errors.append("【設計】fallback の編集指示を読者向けの補足に直す")
    errors.extend(_diagram(point, texts))
    if point.video:
        texts["video.description"] = point.video.description
    descriptions = _descriptions(point)
    p = point.practice
    line = (p.series or p.number_line) if p else None
    errors.extend(_line_errors(descriptions, line))
    if point.practice:
        texts.update(action=point.practice.action, observe=point.practice.observe)
        for i, trial in enumerate(point.practice.trials):
            texts[f"trials[{i}].condition"] = trial.condition
            texts[f"trials[{i}].question"] = trial.question
            p = point.practice
            if _leaks(point, p, trial):
                errors.append(
                    f"【設計】trials[{i}] の正答・理由の先出しを除き result と why に移す"
                )
            texts[f"trials[{i}].why"] = trial.why
            texts[f"trials[{i}].result"] = trial.result
    errors.extend(copy_errors(texts, style))
    if uses_line or line or any("数直線" in text for text in descriptions):
        errors.extend(legend_errors(point))
    return errors


def _diagram(point: Explanation, texts: dict[str, str]) -> list[str]:
    errors = []
    if point.svg:
        svg = point.svg
        texts["svg.description"] = svg.description
        if any(editorial(label) for label in [*svg.labels, *svg.branches]):
            errors.append("【設計】図の手順・分岐から編集指示を除く")
        if parallel_conditions(svg.labels):
            errors.append("【設計】場合別の手順は直列の labels から並列の branches に移す")
        if (
            point.practice
            and svg.position == "after"
            and any(
                figure_first(text)
                for text in (
                    point.reason,
                    point.goal,
                    point.topic,
                    svg.description,
                    point.practice.anchor,
                    point.practice.action,
                    point.practice.observe,
                )
            )
        ):
            errors.append("【設計】図を先に読むなら svg.position を before にする")
        if diagram_instruction(point.svg.description):
            errors.append("【設計】svg.description は作図指示を除き図の順序と意味を読者に伝える")
    return errors


def _descriptions(point: Explanation) -> list[str]:
    p = point.practice
    descriptions = [point.topic, point.goal, point.reason, point.fallback]
    if point.svg:
        descriptions.append(point.svg.description)
    if p:
        descriptions.extend(
            [
                p.anchor,
                p.action,
                p.observe,
                *(t.condition for t in p.trials),
                *(t.question for t in p.trials),
            ]
        )
    return descriptions


def _leaks(point: Explanation, p: Practice, trial: Trial) -> bool:
    visible = (trial.question, trial.condition, p.action, p.observe, *trial.options)
    if point.svg:
        visible = (*visible, point.svg.description, *point.svg.labels, *point.svg.branches)
    label = re.escape(trial.options[trial.correct]) if trial.correct < len(trial.options) else None
    return any(
        trial.why in text
        or (len(trial.result) >= 6 and trial.result in text and text not in trial.options)
        or re.search(r"[（(]正解[）)]", text)
        or (label and re.search(rf"(?:答え|正解)[は：:]\s*{label}", text))
        for text in visible
    )


def legend_errors(point: Explanation) -> list[str]:
    texts = dict(fallback=point.fallback, topic=point.topic, goal=point.goal, reason=point.reason)
    if p := point.practice:
        texts.update(action=p.action, observe=p.observe, anchor=p.anchor)
        for i, t in enumerate(p.trials):
            for field in ("condition", "question", "result", "why"):
                texts[f"trials[{i}].{field}"] = getattr(t, field)
            texts.update({f"trials[{i}].options[{j}]": opt for j, opt in enumerate(t.options)})
    if point.svg:
        texts["svg.description"] = point.svg.description
        for field in ("labels", "branches"):
            texts.update(
                {f"svg.{field}[{j}]": label for j, label in enumerate(getattr(point.svg, field))}
            )
    return [
        f"【設計】{key} の印・表示規約を修正。{LEGEND}、全て紫。結果は小数最大6桁"
        for key, text in texts.items()
        if display_conflict(text)
    ]


def copy_errors(texts: dict[str, str], style: str) -> list[str]:
    errors = []
    polite = bool(re.search("です[・、/ ]*ます|敬体", style))
    plain = bool(re.search("である調|常体|だ・である|^である$", style))
    for field, text in texts.items():
        if (
            field in ("action", "observe") or field.endswith((".condition", ".question"))
        ) and instruction(text):
            errors.append(f"【設計】{field} の制作指示を除き、読者自身の操作・条件・観察に直す")
        if field == "video.description" and editorial(text):
            errors.append("【設計】video.description に編集指示を入れず内容を説明する")
        if polite == plain:
            continue
        mismatch = (
            r"[うくぐすつぬぶむるいだた]。|(?:である|なのだ|からだ|となる|になる|する)$"
            if polite
            else r"(?:です|ます|ました|でした|ません)(?:。|$)"
        )
        if polite:
            text = re.sub(r"(?:です|ます|ください|ました|でした)。", "", text)
        if re.search(mismatch, text):
            errors.append(
                f"【設計】{field} の説明文を要件の{'です・ます' if polite else '常体'}にそろえる"
            )
    return errors


def _line_errors(descriptions: list[str], line: NumberLine | None) -> list[str]:
    for text in descriptions:
        marks = line_needs(text)
        if not supports_marks(line, marks):
            return [
                "【設計】数直線には series または paper.number_line が必要。"
                "比較する印を同じ metrics に指定：" + ",".join(sorted(marks or set()))
            ]
    return []
