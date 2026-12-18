"""構造化した説明の印を、定義済みの静的教材に展開する。"""

import re
import shutil
from html import escape
from pathlib import Path
from typing import Any

from evertome.generation.domain.design import (
    Diagram,
    Editor,
    Explanation,
    Gradient,
    Video,
    VideoBuilder,
)
from evertome.generation.domain.layout import BookPaths


def diagram(paths: BookPaths, name: str, spec: Diagram) -> str:
    """全角で一行14文字。箱の高さと矢印の位置を行数から決める。"""
    y = 8
    elements = []
    for index, label in enumerate(spec.labels):
        if index:
            elements.append(f'<path d="M160 {y}v22m-6 -6 6 6 6 -6" stroke="#15645e" fill="none"/>')
            y += 26
        lines = [label[i : i + 14] for i in range(0, len(label), 14)]
        height = 18 + len(lines) * 24
        elements.append(
            f'<rect x="6" y="{y}" width="308" height="{height}" rx="9" fill="#e4f4ef"/>'
        )
        for i, line in enumerate(lines):
            elements.append(f'<text x="160" y="{y + 27 + i * 24}">{escape(line)}</text>')
        y += height
    desc = escape(spec.description)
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
    return (
        f'<section class="lesson-video"><p>{escape(spec.description)}</p>'
        f'<video controls preload="metadata" src="../media/{name}.webm">{track}</video>'
        f"<details><summary>書き起こし</summary>{escape(transcript)}</details></section>"
    )


def render(paths: BookPaths, name: str, point: Explanation, builder: VideoBuilder | None) -> str:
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
        else:
            blocks.append(f"<p>{escape(point.fallback)}</p>")
    return "".join(dict.fromkeys(blocks))


def insert(
    paths: BookPaths, chapter: str, detail: dict[str, Any], body: str, builder: VideoBuilder | None
) -> tuple[str, list[str]]:
    problems = []
    for section in detail.get("sections", []):
        sid = section["id"]
        for index, raw in enumerate(section.get("points", []), 1):
            if isinstance(raw, str):
                continue
            marker = f"<!--material:{sid}:{index}-->"
            try:
                point = Explanation.model_validate(raw)
                if not point.kinds:
                    continue
                if not re.fullmatch(r"ch[0-9]{2}", chapter) or not re.fullmatch(
                    r"[0-9]+(?:[.][0-9]+)+", sid
                ):
                    raise ValueError("章・節の番号が不正")
                if body.count(marker) != 1:
                    raise ValueError("本文に印を1回置く")
                name = f"lesson-{chapter}-{sid}-{index}"
                body = body.replace(marker, render(paths, name, point, builder))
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
    return body, problems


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
