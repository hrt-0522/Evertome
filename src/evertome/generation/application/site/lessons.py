"""構造化した説明の印を、定義済みの静的教材に展開する。"""

import re
import shutil
import unicodedata
from html import escape, unescape
from pathlib import Path
from typing import Any

from evertome.generation.application.site import stages
from evertome.generation.application.site.number_lines import plot
from evertome.generation.domain.design import (
    CONTROL_RANGES,
    Diagram,
    Editor,
    Explanation,
    Gradient,
    Practice,
    Video,
    VideoBuilder,
    diagram_instruction,
    editorial,
    instruction,
    legend_errors,
    practice_errors,
    supplement,
)
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.line_contract import LEGEND, display_conflict
from evertome.generation.domain.series import missing_line

LINE = 14  # 手順図の 1 行の幅（全角の文字の数）
TOKEN = r"[!-~×÷≤≥≠→]+"
WORD = re.compile(TOKEN + "|.")  # 数・英語の語は途中で折らない
# 記号でつながった式は、囲むかっこも含めて 1 つの塊にする
FORMULA = re.compile(rf"[（「]?{TOKEN}(?: (?:[-+*/=<>×÷≤≥≠→]|==|<=|>=) {TOKEN})+[）」]?|{TOKEN}|.")
NOT_LAST = "（「『【〔"
NOT_FIRST = "、。，．：；？！…〕）」』】・ー％ぁぃぅぇぉっゃゅょァィゥェォッャュョ"


def text_width(text: str) -> float:
    return sum(0.6 if char.isascii() else 1 for char in text)


def together(before: str, word: str) -> bool:
    """離して折れない並びか。始めのかっこのあと、行の頭に置けない字の前、数とその単位。"""
    return (
        before[-1] in NOT_LAST
        or word[0] in NOT_FIRST
        or (before.rstrip()[-1:].isdigit() and not word.isascii())
        or (before[-1].isdigit() and word == " ")
    )


def wrapped(text: str) -> list[str]:
    """手順図の行。日本語の決まりに合わせて折る。1 行より長い語だけは途中で折る。"""
    lines = [""]
    words = [
        word
        for piece in FORMULA.findall(text)
        for word in ([piece] if text_width(piece) <= LINE else WORD.findall(piece))
    ]
    units: list[str] = []
    for word in words:
        if units and together(units[-1], word) and text_width(units[-1] + word) <= LINE:
            units[-1] += word
        else:
            units.append(word)
    if len(units) > 1 and len(units[-1]) == 1:
        units[-2:] = [units[-2] + units[-1]]  # 最後の行を 1 文字だけにしない
    for word in units:
        if text_width(lines[-1] + word) > LINE and word not in NOT_FIRST:
            if lines[-1].strip():
                lines.append("")
            while text_width(word) > LINE:
                size = int(LINE / 0.6)
                lines[-1:] = [word[:size], ""]
                word = word[size:]
        lines[-1] += word
    return [line.strip() for line in lines if line.strip()]


def diagram(paths: BookPaths, name: str, spec: Diagram) -> str:
    """箱の高さと矢印の位置を行数から決める。"""
    y = 8
    elements = []
    for index, label in enumerate(spec.labels):
        if index:
            elements.append(f'<path d="M160 {y}v22m-6 -6 6 6 6 -6" stroke="#15645e" fill="none"/>')
            y += 26
        lines = wrapped(label)
        height = 18 + len(lines) * 24
        elements.append(
            f'<rect x="6" y="{y}" width="308" height="{height}" rx="9" fill="#e4f4ef"/>'
        )
        for i, line in enumerate(lines):
            elements.append(f'<text x="160" y="{y + 27 + i * 24}">{escape(line)}</text>')
        y += height
    # 横幅を増やさず、共通の幹から各終端へ。終端同士は接続しない。
    if spec.branches:
        elements.append(f'<path d="M160 {y}v12H10" stroke="#15645e" fill="none"/>')
        trunk = y + 12
        y += 24
        for label in spec.branches:
            lines = wrapped(label)
            height = 18 + len(lines) * 24
            middle = y + height // 2
            elements.append(
                f'<g><path d="M10 {trunk}V{middle}h18m-6 -6 6 6 -6 6" '
                'stroke="#15645e" fill="none"/>'
                f'<rect x="32" y="{y}" width="282" height="{height}" rx="9" fill="#f6edd8"/>'
            )
            for i, line in enumerate(lines):
                elements.append(f'<text x="173" y="{y + 27 + i * 24}">{escape(line)}</text>')
            elements.append("</g>")
            trunk = middle
            y += height + 12
    description = spec.description
    if diagram_instruction(description):
        description = " → ".join(spec.labels)
    if spec.branches:
        description += "　場合分け：" + " ／ ".join(spec.branches)
    desc = escape(description)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 {y + 8}" '
        f'font-family="sans-serif" font-size="16" fill="#113532" text-anchor="middle">'
        f"<title>{desc}</title>{''.join(elements)}</svg>"
    )
    paths.images_dir.mkdir(parents=True, exist_ok=True)
    (paths.images_dir / f"{name}.svg").write_text(svg, encoding="utf-8")
    return (
        '<figure><img class="lesson-diagram" '
        f'src="../images/{name}.svg" alt="{desc}"><figcaption>{desc}</figcaption></figure>'
    )


def editor(spec: Editor) -> str:
    source = escape(spec.source)
    listing = f"<pre><code>{source}</code></pre><p>期待する出力：{escape(spec.expected)}</p>"
    if spec.language != "python-int-v1":
        return f"<p>{escape(spec.language)}（表示のみ）</p>" + listing
    return (
        listing + '<section class="lesson-editor">'
        "<p>Python の一部だけを実行します。9桁以内の整数、変数への代入、print(式)。"
        "変数は英小文字で始め、英小文字・数字・_ を使います。1行1文、式の + - * // は1回まで。"
        "末尾の while True: は次の行に空白4個と pass または print(式) のみ。"
        "最大2048文字、1秒、出力1024文字。外部通信や import は使えません。</p>"
        '<label>計算を変更<textarea rows="5" maxlength="2048" spellcheck="false">'
        f"{source}</textarea></label>"
        "<div hidden><button>実行</button> <button disabled>停止</button> "
        '<button>初期化</button></div><output aria-live="polite"></output></section>'
    )


def animation(spec: Gradient) -> str:
    values = spec.positions()
    scale = max(map(abs, values)) or 1
    rows = []
    for i, x in enumerate(values):
        u = x / scale
        label = f"{i} 歩目：x = {x:g}、損失 = {x * x:g}"
        rows.append(f'<li data-x="{160 + 140 * u:g}" data-y="{164 - 144 * u * u:g}">{label}</li>')
    start = values[0] / scale
    return (
        f'<section class="lesson-gradient" data-start="{spec.start}">'
        f"<p>損失 x² ｜学習率の初期値 {spec.rate:g}。"
        "各ステップで x から学習率 × 2x を引きます。</p>"
        '<div hidden class="lesson-rate"><label>学習率 '
        f'<input type="number" min="0" max="1.5" step="any" required value="{spec.rate}"></label>'
        "<p>0 より大きく 1.5 以下。0.25 と 1.5 で損失を比べましょう。"
        "この図と数表だけが変わり、軸は全ステップに合わせて伸縮します。</p>"
        '<p role="alert"></p></div>'
        '<svg viewBox="0 0 320 192" role="img" aria-label="損失曲線上の現在位置">'
        '<path d="M20 164H300 M160 12V174" stroke="#64748b"/>'
        '<path d="M20 20Q160 308 300 20" fill="none" stroke="#185953" stroke-width="3"/>'
        f'<circle cx="{160 + 140 * start:g}" cy="{164 - 144 * start * start:g}" '
        'r="6" fill="#c2410c"/>'
        '<text x="160" y="188">0</text><text x="302" y="164">x</text></svg>'
        f'<output aria-live="polite">0 歩目：x = {spec.start:g}、損失 = {spec.start**2:g}</output>'
        "<div hidden><button>再生</button> <button>一時停止</button> "
        "<button>一歩進む</button> <button>初期化</button></div>"
        f"<details><summary>各ステップの値</summary><ol>{''.join(rows)}</ol></details></section>"
    )


def video(paths: BookPaths, name: str, spec: Video, builder: VideoBuilder | None) -> str:
    if builder is None:
        raise ValueError("動画の書き出しが未設定")
    folder = paths.build_dir / "media"
    folder.mkdir(parents=True, exist_ok=True)
    content = builder(paths.assets_dir, spec)
    (folder / f"{name}.webm").write_bytes(content)
    track = ""
    transcript = spec.transcript or ""
    if spec.gradient:
        lines = [
            f"{i} 歩目：x = {x:g}、損失 = {x * x:g}"
            for i, x in enumerate(spec.gradient.positions())
        ]
        transcript = "。".join(lines)
        cues = [
            f"00:00:{i:02}.000 --> 00:00:{i + 1:02}.000\n{line}\n" for i, line in enumerate(lines)
        ]
        (folder / f"{name}.vtt").write_text("WEBVTT\n\n" + "\n".join(cues), encoding="utf-8")
        track = (
            f'<track default kind="captions" srclang="ja" label="日本語" src="../media/{name}.vtt">'
        )
    description = spec.description
    if editorial(description):
        description = "動画の内容は書き起こしでも確認できます。"
    return (
        f'<section class="lesson-video"><p>{escape(description)}</p>'
        f'<video controls preload="metadata" src="../media/{name}.webm">{track}</video>'
        f"<details><summary>書き起こし</summary>{escape(transcript)}</details></section>"
    )


def workspace(paths: BookPaths, name: str, point: Explanation, builder: VideoBuilder | None) -> str:
    """同じ説明に属する教材だけをまとめる。出力と初期値は検証済み。"""
    code, spec = point.editor, point.animation
    assert code and spec
    percent = code.expected
    values = spec.positions()
    scale = max(map(abs, values)) or 1
    rows = []
    dots = []
    for i, x in enumerate(values):
        u = x / scale
        cx, cy = 160 + 140 * u, 164 - 144 * u * u
        rows.append(
            f'<tr data-x="{cx:g}" data-y="{cy:g}"><th scope="row">{i}</th>'
            f"<td>{x:g}</td><td>{x * x:g}</td><td>{x * x:g}</td></tr>"
        )
        dots.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="3.5"/>')
    extra = []
    for kind in point.kinds:
        if kind == "svg" and point.svg:
            extra.append(diagram(paths, name, point.svg))
        if kind == "video" and point.video:
            extra.append(
                f"<div><b>解説動画　初期例 {percent}%（固定）</b>"
                + video(paths, name, point.video, builder)
                + "</div>"
            )
    return (
        f'<section class="lesson-workspace" aria-label="{escape(point.topic)}">'
        "<header><span>実験ノート</span>"
        f"<h3>{escape(point.topic)}</h3></header><p>{escape(point.goal)}</p>"
        '<div class="experiment-grid">'
        '<section class="lesson-editor"><b>01　学習率を決める</b>'
        "<p>1〜150 の整数をひとつ出力します。値を 25 と 150 に変え、実行して比べましょう。</p>"
        "<label>Python（整数計算）"
        '<textarea readonly rows="5" maxlength="2048" spellcheck="false">'
        f"{escape(code.source)}</textarea></label>"
        "<div hidden><button>実行</button> <button disabled>停止</button> "
        "<button>初期化</button></div>"
        f'<output aria-live="polite">初期の学習率　{percent}%</output>'
        "<details><summary>使える式と実行の制限</summary>"
        "9桁以内の整数、代入、print(式) を1行に1文。式の + - * // は1回まで。"
        "最大2048文字、実行は1秒まで。通信や import はできません。</details></section>"
        f'<section class="lesson-gradient" data-start="{spec.start}" data-percent="{percent}">'
        "<b>02　損失の変化を追う</b>"
        f"<p>学習率 <strong>{percent}%</strong>　｜　{spec.steps} 歩後の損失 "
        f"<strong>{values[-1] ** 2:g}</strong></p>"
        '<svg viewBox="0 0 320 192" role="img" aria-label="損失曲線と各ステップの位置">'
        '<path d="M20 20H300 M20 68H300 M20 116H300" stroke="#dce7e4" stroke-dasharray="3 4"/>'
        '<path d="M20 164H300 M160 12V174" stroke="#93aaa8"/>'
        '<path d="M20 20Q160 308 300 20" fill="none" stroke="#15776c" stroke-width="2.5"/>'
        '<text x="160" y="188">0</text><text x="306" y="168">x</text>'
        f'<text class="minimum" x="20" y="183">{-scale:g}</text>'
        f'<text class="maximum" x="300" y="183" text-anchor="end">{scale:g}</text>'
        '<text x="168" y="21">損失 x²</text>'
        f'<g class="positions">{"".join(dots)}</g>'
        f'<circle class="current" cx="{160 + 140 * spec.start / scale:g}" '
        f'cy="{164 - 144 * (spec.start / scale) ** 2:g}" r="6"/>'
        "</svg>"
        f'<output aria-live="polite">0 歩目：x = {spec.start:g}、損失 = {spec.start**2:g}</output>'
        "<div hidden><button>再生</button> <button>一時停止</button> "
        "<button>一歩進む</button></div></section></div>"
        '<p class="update-rule">更新式　x ← x − 学習率 × 2x　'
        "（図の目盛りは計算結果に合わせて変わります）</p>"
        "<table><thead><tr><th>歩数</th><th>位置 x</th><th>損失 x²</th>"
        f"<th>初期例の損失（{percent}%）</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
        + (
            ""
            if point.practice or editorial(point.fallback)
            else f"<p>{escape(point.fallback)}</p>"
        )
        + f'<div class="experiment-extra">{"".join(extra)}</div></section>'
    )


def render(paths: BookPaths, name: str, point: Explanation, builder: VideoBuilder | None) -> str:
    if point.link:
        return workspace(paths, name, point, builder)
    blocks = []
    for kind in point.kinds:
        if kind == "svg" and point.svg:
            blocks.append(diagram(paths, name, point.svg))
        elif kind == "video" and point.video:
            blocks.append(video(paths, name, point.video, builder))
        elif kind == "animation" and point.animation:
            blocks.append(animation(point.animation))
        elif kind == "editor" and point.editor:
            blocks.append(editor(point.editor))
        elif kind == "stage" and point.stage:
            chapter_part = name.rsplit("-", 2)
            anchor = stages.anchor_of(chapter_part[1], int(chapter_part[2]))
            questions = stages.asked(point.practice.trials if point.practice else [])
            blocks.append(stages.block(point.stage, anchor, questions))
        else:
            if not point.practice and not editorial(point.fallback):
                blocks.append(f"<p>{escape(point.fallback)}</p>")
    return "".join(dict.fromkeys(blocks))


def series_number(value: float) -> str:
    # 小数3桁までの入力値を JS の表示と同じく、桁を落とさず十進で示す。
    return str(int(value)) if value.is_integer() else str(value)


def practice_block(p: Practice, fallback: str, anchor_id: str) -> str:
    # 制作用の指示や誤解の分析はブラウザに渡さない。
    omit = {"action", "observe", "misconception", "number_line", "anchor"}
    # 比較教材は試行後の観察文も従来の承認済み実測に含む。
    if p.mode == "compare" and not instruction(p.observe):
        omit.remove("observe")
    if not p.series:
        omit.add("series")
    trials = [
        t.model_copy(update={"condition": f"条件 {i}"}) if instruction(t.condition) else t
        for i, t in enumerate(p.trials, 1)
    ]
    data = escape(p.model_copy(update={"trials": trials}).model_dump_json(exclude=omit))
    content = ""
    if s := p.series or p.number_line:
        initial = "、".join(map(series_number, s.data))
        content = f"<p>{escape(s.label)}（{escape(s.unit)}） {initial}</p>"
        content += plot(s, s.data, initial=True)
    for n, t in enumerate(trials, 1):
        condition = escape(t.condition)
        unit = ""
        result = t.result
        if p.series:
            unit = "個" if p.series.targets[n - 1] == "count" else p.series.unit
            result += unit
            change = (
                f"{series_number(t.values[0])}{escape(p.series.unit)} を追加"
                if len(t.values) == 1
                else f"{int(t.values[0]) + 1}番目を "
                f"{series_number(t.values[1])}{escape(p.series.unit)} に変更"
            )
            condition += f"（初期状態から {change}）"
        choices = " ／ ".join(escape(opt + unit) for opt in t.options)
        answer = [result, t.why]
        if p.answer_order == "reason-first":
            answer.reverse()
        if p.answer_order == "ascending-first" and p.series:
            ordered = sorted(p.series.changed(t.values))
            answer.insert(0, f"昇順（{p.series.unit}）" + "、".join(map(series_number, ordered)))
        solution = "　".join(map(escape, answer))
        chart = plot(p.series, p.series.changed(t.values), initial=False) if p.series else ""
        content += (
            f'<div class="practice-trial"><p>{condition}　{escape(t.question)}</p>'
            f"<p>{choices}</p><details><summary>問{n}の答えと理由</summary>"
            f"<p>{solution}</p>{chart}</details></div>"
        )
    if extra := supplement(p, fallback):
        content += (
            '<details class="practice-extra"><summary>補足を読む</summary>'
            f"<p>{escape(extra)}</p></details>"
        )
    if p.mode == "series" and p.series:
        return f'<div id="{anchor_id}" data-series="{data}">{content}</div>'
    if p.mode == "paper":
        return f'<div id="{anchor_id}">{content}</div>'
    return f'<div data-inline="{p.mode}" id="{anchor_id}" data-practice="{data}">{content}</div>'


def check_position(body: str, marker: str, sid: str, practice: Practice) -> None:
    before = body.split(marker)[0]
    headings = list(re.finditer(r"<h2\b[^>]*>(.*?)</h2>", before, re.S))
    if not headings or not re.match(
        re.escape(sid) + r"(?:\s|$)", unescape(re.sub("<[^>]*>", "", headings[-1][1])).strip()
    ):
        raise ValueError(f"{sid} 節内に置く")
    section = before[headings[-1].end() :]
    # A paragraph or the text of the current list item must immediately precede the marker.
    chunks = re.split(r"<(p|li)\b[^>]*>", section)
    last = chunks[-1].strip().removesuffix("</p>")
    text = unescape(re.sub("<[^>]*>", "", last))
    if (
        len(chunks) < 3
        or (chunks[-2] == "p" and not chunks[-1].strip().endswith("</p>"))
        or (chunks[-2] == "li" and not body.split(marker, 1)[1].lstrip().startswith("</li>"))
        or re.search(r"</?(?:p|li|h[2-6]|figure|pre|section|div)\b|<!--", last)
        or practice.anchor not in text
    ):
        raise ValueError(f"「{practice.anchor}」を含む説明の直後に置く")


def prose_key(text: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text))


def repeated_choices(fragment: str, marker: str, spec: Practice) -> bool:
    before, _, after = fragment.partition(marker)
    intro = re.split(r"<(?:p|li|h[1-6])\b[^>]*>", before)[-1]
    following = re.split(r"<(?:h[1-6]|pre|figure)\b|<!--material:", after)[0][:320]
    text = unescape(re.sub(r"<[^>]*>", " ", intro + following))
    if re.search(r"選択肢\s*[:：]|①.*②|[AＡ][.．:：)）].+[BＢ][.．:：)）]", text, re.S):
        return True
    for trial in spec.trials:
        labels = "|".join(map(re.escape, trial.options))
        if re.search(rf"(?:{labels})\s*[/／|｜]\s*(?:{labels})(?![0-9])", text):
            return True
    return False


# 計算欄を案内する言い方。どれか 1 つが、その節の本文にあればよい
EDITOR_GUIDES = ("計算欄", "入力欄", "書き換え", "書きかえ", "値を変え", "数を変え")


def unguided_editors(detail: dict[str, Any], fragment: str) -> list[str]:
    """計算欄があるのに、節の本文が一度も案内していない所。

    計算欄は組み立てるときに差し込まれ、原稿には印しかないので、読み返しても気づきにくい。
    """
    texts = {}
    for block in re.split(r"<h2\b[^>]*>", fragment)[1:]:
        title, _, rest = block.partition("</h2>")
        number = re.sub(r"<[^>]*>", "", title).split()[0:1]
        body = re.sub(r"<(pre|code)\b.*?</\1>", "", rest, flags=re.S)
        texts["".join(number)] = unescape(re.sub(r"<[^>]*>", "", body))
    return [
        f"{section['id']} の計算欄「{point['topic']}」を、本文が案内していない"
        for section in detail.get("sections", [])
        if section["id"] in texts
        and not any(guide in texts[section["id"]] for guide in EDITOR_GUIDES)
        for point in section["points"]
        if isinstance(point, dict) and "editor" in (point.get("kinds") or [])
    ]


def practice_problems(detail: dict[str, Any], fragment: str) -> list[str]:
    """改稿候補と執筆の両方で、同じ原稿・設計の対応を検査する。"""
    errors = []
    expected = set()
    prose = prose_key(unescape(re.sub(r"<[^>]*>", "", fragment)))
    uses_line = False
    if detail.get("quality_version"):
        uses_line = any(
            isinstance(pt, dict)
            and (p := pt.get("practice"))
            and (p.get("series") or p.get("number_line"))
            for sec in detail["sections"]
            for pt in sec["points"]
        )
        for block in re.split(r"<h2\b[^>]*>", fragment)[1:]:
            title, _, rest = block.partition("</h2>")
            sid = re.split(r"\s+", unescape(re.sub("<[^>]*>", "", title)).strip(), maxsplit=1)[0]
            part = next((sec for sec in detail["sections"] if sec["id"] == sid), None)
            if not part:
                continue
            lines = [
                p.get("series") or p.get("number_line")
                for pt in part["points"]
                if isinstance(pt, dict) and (p := pt.get("practice"))
            ]
            body = re.sub(r"<(pre|code)\b.*?</\1>", "", rest, flags=re.S)
            body = re.sub(r"</(?:p|li|h3)>", "\n", body)
            text = unescape(re.sub(r"<[^>]*>", "", title + "\n" + body))
            if uses_line and display_conflict(text):
                errors.append(
                    f"{sid} 本文の凡例・表示桁が不一致。{LEGEND}、全て紫。結果は小数最大6桁"
                )
            if missing_line(text, [set(line.get("metrics", [])) for line in lines if line]):
                errors.append(
                    f"{sid} 本文が約束した数直線と同じ節の印が不一致。設計に沿う説明に直す"
                )
    for section in detail.get("sections", []):
        sid = section["id"]
        for index, point in enumerate(section.get("points", []), 1):
            if not isinstance(point, dict) or not point.get("practice"):
                continue
            try:
                if uses_line:
                    errors.extend(
                        f"{msg}（{sid} #{index}）"
                        for msg in legend_errors(Explanation.model_validate(point))
                    )
                spec = Practice.model_validate(point["practice"])
            except ValueError:
                errors.append(f"{sid} #{index} の操作の設定が不正")
                continue
            errors.extend(f"【設計】{sid} #{index}：{error}" for error in practice_errors(spec))
            marker = f"<!--material:{sid}:{index}:{spec.mode}-->"
            expected.add(marker)
            if any(prose_key(t.question) in prose_key(spec.anchor) for t in spec.trials):
                errors.append(f"【設計】{sid} #{index} の anchor に問題文を含めず前提の語句にする")
            elif any(prose_key(t.question) in prose for t in spec.trials):
                errors.append(f"{marker} と本文の設問が重複。本文には前提と印だけを残す")
            if marker in fragment and repeated_choices(fragment, marker, spec):
                errors.append(f"{marker} の選択肢は設計から生成する。本文の一覧を除く")
            # 補足の要否は要件と意味で査読する。正答や解法の転記はここで止める。
            extra = prose_key(point.get("fallback", ""))
            answers = [t.why for t in spec.trials]
            if any(prose_key(t.result) in extra for t in spec.trials):
                answers.append(extra)
            if any(len(key := prose_key(text)) >= 8 and key in prose for text in answers):
                errors.append(f"{marker} の解説が本文と重複。理由や補足の転記を除く")
            if fragment.count(marker) != 1:
                errors.append(f"{marker} を本文に1回置く")
                continue
            try:
                check_position(fragment, marker, sid, spec)
            except ValueError as exc:
                errors.append(f"{marker}：{exc}")
    for extra in re.findall(r"<!--material:[^>]*?:[^:>]*?:[^:>]*?-->", fragment):
        if extra not in expected:
            errors.append(f"設計と違う印 {extra} を確認する")
    if re.search(r"<[^>]+\sdata-(?:practice|series)\s*=", fragment, re.I):
        errors.append("操作の設定は設計から生成する。原稿には印だけを置く")
    if expected and re.search(r"<div\s+data-inline=", fragment):
        errors.append("設計で宣言した操作図を原稿に重ねて置かない")
    return errors


def insert(
    paths: BookPaths, chapter: str, detail: dict[str, Any], body: str, builder: VideoBuilder | None
) -> tuple[str, list[str]]:
    problems = [f"教材 {chapter} {error}" for error in practice_problems(detail, body)]
    seen: set[str] = set()
    for section in detail.get("sections", []):
        sid = section["id"]
        for index, raw in enumerate(section.get("points", []), 1):
            if isinstance(raw, str):
                continue
            marker = f"<!--material:{sid}:{index}-->"
            try:
                point = Explanation.model_validate(raw)
                practice = point.practice
                if practice:
                    errors = practice_errors(practice)
                    if errors:
                        raise ValueError("、".join(errors))
                    marker = f"<!--material:{sid}:{index}:{practice.mode}-->"
                if not point.kinds and not practice:
                    continue
                if not re.fullmatch(r"ch[0-9]{2}", chapter) or not re.fullmatch(
                    r"[0-9]+(?:[.][0-9]+)+", sid
                ):
                    raise ValueError("章・節の番号が不正")
                if body.count(marker) != 1:
                    raise ValueError("本文に印を1回置く")
                name = f"lesson-{chapter}-{sid}-{index}"
                block = ""
                if practice:
                    signature = practice.mode + str(
                        [(t.condition, t.question) for t in practice.trials]
                    )
                    if signature in seen:
                        raise ValueError("同じ操作と問いが重複。別の条件にする")
                    seen.add(signature)
                    block = practice_block(
                        practice, point.fallback, "learn-" + sid.replace(".", "-") + f"-{index}"
                    )
                if practice and point.svg and point.svg.position == "before":
                    block = diagram(paths, name, point.svg) + block
                    point = point.model_copy(
                        update={"kinds": [k for k in point.kinds if k != "svg"], "svg": None}
                    )
                body = body.replace(marker, block + render(paths, name, point, builder))
            except ValueError as exc:
                problems.append(f"教材 {chapter} {marker}：{exc}")
    if "<!--material:" in body and not problems:
        problems.append(f"教材 {chapter}：設計にない印")
    if 'class="lesson-editor"' in body:
        asset(paths, "python-int.js")
        body += asset(paths, "editor.js")
    if 'class="lesson-gradient"' in body:
        body += asset(paths, "gradient.js")
    if 'class="lesson-' in body:
        body = asset(paths, "lesson.css") + body
    if 'class="stage"' in body:
        body = asset(paths, "stage.css") + asset(paths, "stage.js") + body
    if "data-series=" in body:
        body = asset(paths, "series.js") + body
    if 'class="line-plot"' in body:
        body = asset(paths, "series.css") + body
    if "data-inline=" in body:
        body = inline_figures(paths, body, chapter, problems)
    elif "data-series=" in body:
        body = lazy_media(body)
    return body, list(dict.fromkeys(problems))


def asset(paths: BookPaths, filename: str) -> str:
    """配信先の CSP に合わせて、同梱の固定ファイルだけを同じオリジンから読む。"""
    target = paths.stylesheet_path.parent / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).with_name(filename)
    if not target.exists() or source.read_bytes() != target.read_bytes():
        shutil.copyfile(source, target)
    if filename.endswith(".css"):
        return f'<link rel="stylesheet" href="../assets/{filename}">'
    return f'<script defer src="../assets/{filename}"></script>'


def inline_figures(paths: BookPaths, body: str, chapter: str, problems: list[str]) -> str:
    """操作図の選択は固定名だけ。原稿の代替説明をそのまま静的な紙面に残す。"""
    kinds = set(CONTROL_RANGES) - {"paper"}
    markers = re.findall(r'<div data-inline="([a-z]+)"><p>[^<>]+</p></div>', body)
    if set(markers) - {"secant", "difference", "gradient", "chain", "descent", "paths"}:
        problems.append(f"教材 {chapter}：この操作には設計に対応する印が必要")
        return body
    markers += re.findall(
        r'<div data-inline="([a-z]+)" id="learn-[0-9-]+" data-practice="[^"]+">', body
    )
    if len(markers) != body.count("data-inline=") or not set(markers) <= kinds:
        problems.append(f"教材 {chapter}：操作図の種類または代替説明を確認してください")
        return body

    return asset(paths, "inline.css") + asset(paths, "inline.js") + lazy_media(body)


def lazy_media(body: str) -> str:
    # 先頭の画像と明示指定は保ち、後続の図（実験ノートを含む）を遅延読み込みにする。
    first = True

    def lazy(match: re.Match[str]) -> str:
        nonlocal first
        tag = match[0]
        if first or re.search(r"\sloading\s*=", tag, re.I):
            first = False
            return tag
        return tag.replace("<img ", '<img loading="lazy" ', 1)

    body = re.sub(r"<img [^>]*>", lazy, body)
    body = re.sub(r'(<video\b[^>]*?\s)preload="metadata"', r'\1preload="none"', body)
    return body
