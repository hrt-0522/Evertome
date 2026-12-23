"""紙面と操作図の共通の初期表示。単位・位置・印の形を自由記述から切り離す。"""

from html import escape

from evertome.generation.domain.series import LABELS, MARKS, NumberLine, displayed

SHAPES = {
    "mean": "M0 -7 7 0 0 7 -7 0Z",
    "median": "M0 -7 7 7 -7 7Z",
    "min": "M-6 -6H6V6H-6Z",
    "max": "M-2 -7H2V-2H7V2H2V7H-2V2H-7V-2H-2Z",
}


def number(value: float) -> str:
    return format(displayed(value), "f").rstrip("0").rstrip(".") if value else "0"


def plot(s: NumberLine, data: list[float], *, initial: bool) -> str:
    def x(n: float) -> float:
        return 16 + 288 * (n - s.low) / (s.high - s.low)

    rows: list[list[float]] = []
    dots = []
    for i, n in enumerate(data):
        pos = x(n)
        row = next(
            (j for j, xs in enumerate(rows) if all(abs(pos - a) > 16 for a in xs)), len(rows)
        )
        if row == len(rows):
            rows.append([])
        rows[row].append(pos)
        dots.append(
            f'<circle data-index="{i}" cx="{pos:.6f}" cy="{-13 - 17 * row}" r="6" fill="#17645e"/>'
        )
    top = 25 + 17 * len(rows)
    unit = escape(s.unit)
    values = "、".join(map(number, data))
    axis = (
        f'<svg class="line-axis" role="img" '
        f'aria-label="{escape(s.label)}の数直線（{unit}）{values}" '
        f'viewBox="0 {-top} 320 {top + 34}">'
        '<path d="M16 0H304M16 -5v10M304 -5v10" stroke="currentColor"/>'
        + "".join(dots)
        + f'<text x="5" y="26">{number(s.low)}</text>'
        f'<text x="315" y="26" text-anchor="end">{number(s.high)}</text></svg>'
    )
    marks = []
    legend = []
    for key, value in s.measure(data).items():
        if key not in MARKS:
            continue
        y = 10 + 20 * len(marks)
        marks.append(
            f'<path d="M16 {y}h288" stroke="#91aaa5"/>'
            f'<path data-mark="{key}" transform="translate({x(value):.6f} {y})" '
            f'd="{SHAPES[key]}" fill="#573c90"/>'
        )
        legend.append(
            f'<span data-legend="{key}">{MARKS[key]} {LABELS[key]} {number(value)}{unit}</span>'
        )
    body = ""
    if marks:
        body = (
            f'<div class="line-key"><svg aria-hidden="true" viewBox="0 0 320 {20 * len(marks)}">'
            + "".join(marks)
            + '</svg><div class="line-labels">'
            + "".join(legend)
            + "</div></div>"
        )
        if initial:
            body = f"<details><summary>初期値の印と凡例</summary>{body}</details>"
    return f'<figure class="line-plot">{axis}{body}</figure>'
