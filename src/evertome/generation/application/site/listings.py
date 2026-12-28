"""原稿の掲載コードを保持し、設計と照合して固定の実行部品を添える。"""

import hashlib
import json
import re
from html import escape, unescape
from pathlib import Path
from typing import Any

from evertome.generation.application.site.lab_policy import inspect_source
from evertome.generation.application.site.lessons import asset
from evertome.generation.domain.design import Listing
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ports import Renderer

SOURCE = re.compile(r"<pre\b[^>]*>\s*<code\b[^>]*>(.*?)</code>\s*</pre>", re.S)
HERE = Path(__file__).parent
PIN = "eef856fb29d0ab68e5d7d0cf1536715e48d042c781f46522711127fc2f7b5750"


def worker_bytes() -> bytes:
    policy = (HERE / "lab_policy.py").read_text(encoding="utf-8")
    source = (HERE / "lab-worker.js").read_text(encoding="utf-8")
    data = source.replace("__LAB_POLICY__", json.dumps(policy, ensure_ascii=False)).encode()
    if hashlib.sha256(data).hexdigest() != PIN:
        raise ValueError("配布先の Worker 指紋を確認してください")
    return data


def validate(paths: BookPaths, chapter: str, spec: Listing, source: str) -> None:
    if errors := spec.problems():
        raise ValueError("、".join(errors))
    file = paths.code_dir / chapter / spec.file
    if not file.resolve().is_relative_to(paths.root.resolve()) or not file.is_file():
        raise ValueError("対応ファイルがない")
    if source.removesuffix("\n") != file.read_text(encoding="utf-8").removesuffix("\n"):
        raise ValueError("本文とコードファイルの内容が違う")
    if spec.fallback:
        log = paths.verify_dir / chapter / (spec.file + ".json")
        if not log.resolve().is_relative_to(paths.verify_dir.resolve()) or not log.is_file():
            raise ValueError("静的出力の検証記録がない")
        if json.loads(log.read_text(encoding="utf-8")) != {
            "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
            "stdout": spec.stdout,
        }:
            raise ValueError("検証したコードまたは出力が違う")
        return
    if len(source) > 20000 or bool(spec.mock) != ("mock_api(" in source):
        raise ValueError("2万文字以内。外部応答は明示した固定 mock_api を使う")
    if spec.file.endswith(".py"):
        _, _, names = inspect_source(source)
        if names != spec.figures:
            raise ValueError(f"PNG の順番または名前が違う {names}")


def expand(
    paths: BookPaths, chapter: str, detail: dict[str, Any], body: str, *, publish: bool = True
) -> tuple[str, list[str]]:
    raw = detail.get("listings")
    if raw is None:
        return body, []
    errors: list[str] = []
    blocks = list(SOURCE.finditer(body))
    if len(raw) != len(blocks):
        errors.append(f"掲載コードは設計 {len(raw)} 件、本文 {len(blocks)} 件。欠落と重複を確認")
    used = set()
    output = []
    last = 0
    live = False
    for item, block in zip(raw, blocks, strict=False):
        try:
            spec = Listing.model_validate(item)
            caption = body[last : block.start()].rstrip().rsplit("<p", 1)[-1]
            if not caption.endswith("</p>") or not re.search(
                rf"(?<![\w.-]){re.escape(spec.file)}(?![\w.-])", unescape(caption)
            ):
                raise ValueError("ファイル名を直前の段落に明記し設計順に置く")
            if spec.file in used or "<" in block[1]:
                raise ValueError("重複またはコード内のタグ")
            used.add(spec.file)
            validate(paths, chapter, spec, unescape(block[1]))
        except (ValueError, OSError, SyntaxError, RecursionError) as exc:
            errors.append(f"{item.get('file', '?')}：{exc}")
            continue
        language = spec.file.split(".")[-1]
        attrs = f'id="run-{spec.file.replace(".", "-")}" class="lab"'
        if not spec.fallback:
            live = True
            attrs += (
                f' data-lang="{language}" data-file="{spec.file}" data-mock="{escape(spec.mock)}"'
            )
        preview = spec.stdout.rstrip("\n") + "\n" + "、".join(spec.figures)
        summary = "検証時の出力と図の名前" if spec.figures else "検証時の出力"
        output.extend(
            [
                body[last : block.start()],
                f"<section {attrs}>",
                block[0],
                f"<p>{escape(spec.fallback)}</p>" if spec.fallback else "",
                f"<details><summary>{summary}</summary><samp>{escape(preview.strip('\n'))}</samp></details></section>",
            ]
        )
        last = block.end()
    if len(raw) < len(detail.get("code", [])):
        errors.append("計画したコードに対応する掲載例が足りません")
    if errors:
        return body, [f"教材 {chapter} {e}" for e in errors]
    head = ""
    if publish and live:
        head = asset(paths, "lab.css") + asset(paths, "lab.js")
        (paths.stylesheet_path.parent / "lab-worker.js").write_bytes(worker_bytes())
    return head + "".join(output) + body[last:], []


def verify(paths: BookPaths, chapter: str, detail: dict[str, Any], renderer: Renderer) -> list[str]:
    """対応を確認した掲載コードを実行し、読者と同じランタイムで出力を検査する。"""
    if detail.get("listings") is None:
        return []
    source = paths.draft_path(chapter).read_text(encoding="utf-8")
    _, errors = expand(paths, chapter, detail, source, publish=False)
    if errors:
        return errors
    examples = []
    for item, block in zip(detail["listings"], SOURCE.finditer(source), strict=True):
        spec = Listing.model_validate(item)
        if not spec.fallback:
            examples.append(
                dict(
                    **spec.model_dump(),
                    language=spec.file.split(".")[-1],
                    source=unescape(block[1]),
                )
            )
    if not examples:
        return []
    results = renderer.verify_programs(worker_bytes().decode(), examples)
    return [f"教材 {chapter} {error}" for error in results]
