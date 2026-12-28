"""--simulate のときの実行フェーズの役の出力（利用枠を使わずにグラフを通す）。

- 執筆：設計書の節・図のとおりに、機械の検査を通る原稿・図・参考文献を書いたことにする
- 内容の検査：ch02 の初回だけ誤りを 1 件返し、再検査で通す（「次の周」の経路を通すため）
- 出典の検査：いつも通す
- 台帳の候補：ch01 で 1 件決め、ch03 で同じ決めごとに別の値を返す（矛盾の記録を通すため）
- コードの検証（book.json の verify_code）が入っていれば、執筆は code/<章>/example.py も書く。
  検証役は ch01 の最初の 1 回だけ失敗を返す（関門で落ちて次の周に行く経路を通すため）
- 書き直している章の項目に「書き直せない」とあれば、どの周でも台帳にない出典のキーを書いて
  機械の検査で落ちる
  （修正のフェーズで章を書き直せなかった経路を通すため）
"""

import html
import re
from typing import Any

from evertome.generation.application.checks import chapter_plan
from evertome.generation.application.loops import SimulatedRequest
from evertome.generation.application.reports import CITATION_REVIEW, CODE_VERIFY, CONTENT_REVIEW
from evertome.generation.application.services import BookServices, settings_of
from evertome.generation.domain.design import TOC_MARKER, page_number
from evertome.generation.domain.layout import COVER_ID, figure_number, is_appendix

REFERENCE_KEY = "SIM-REF"


def chapter_in(prompt: str) -> str:
    """プロンプトの「今回の対象」のページ。表紙の本文（index）のプロンプトには章の ID も並ぶので、
    先に「今回の対象」を見る（#80）。"""
    target = re.search(rf"今回の対象[：\s]*(ch\d{{2}}|app[A-Z]|{COVER_ID})\b", prompt)
    if target:
        return target.group(1)
    match = re.search(r"(ch\d{2})", prompt)
    return match.group(1) if match else "ch01"


def figure_html(title: str) -> str:
    return (
        '<!doctype html><html lang="ja"><head><meta charset="utf-8">'
        '<link rel="stylesheet" href="../site/assets/book.css"></head>'
        '<body class="m-0 h-[720px] w-[1280px] overflow-hidden bg-white font-sans text-ink">'
        f'<div class="relative h-[720px] w-[1280px]" role="img" aria-label="{html.escape(title)}">'
        '<div class="node-main absolute left-[440px] top-[300px] h-[120px] w-[400px] text-[18px]">'
        f"{html.escape(title)}</div>"
        "</div></body></html>\n"
    )


def write_chapter(services: BookServices, chapter_id: str) -> None:
    paths = services.paths
    design = services.plan.latest_design()
    assert design is not None
    plan = chapter_plan(design, chapter_id)
    number = figure_number(chapter_id)  # 図のファイル名は ID の番号（表紙は 00。#80）
    shown = page_number(design["outline"], chapter_id)  # 見出し・キャプションは並び順（#60）
    figures = plan.detail.get("figures", [])
    if not figures and not is_appendix(chapter_id):
        figures = [{"title": "全体像"}]
    paths.figures_dir.mkdir(parents=True, exist_ok=True)
    figure_blocks = []
    for index, figure in enumerate(figures, start=1):
        name = f"fig-{number}-{index:02d}_figure-{index}"
        (paths.figures_dir / f"{name}.html").write_text(
            figure_html(figure["title"]), encoding="utf-8"
        )
        title = html.escape(figure["title"])
        figure_blocks.append(
            '<figure class="my-8 border-2 border-ink bg-white p-4">'
            f'<img src="../images/{name}.png" width="1280" height="720" alt="{title}"'
            ' class="w-full">'
            f'<figcaption class="mt-3 text-[14px]">図 {shown}-{index}：{title}</figcaption>'
            "</figure>"
        )
    sections = plan.detail.get("sections", []) or [{"id": f"{shown}.1", "title": "本文"}]
    blocks = []
    for index, section in enumerate(sections):
        blocks.append(
            f'<h2 id="s{section["id"].replace(".", "-")}" class="mt-12 text-[22px] font-bold">'
            f"{section['id']}　{html.escape(section['title'])}</h2>"
            f"<p>{html.escape(section['title'])}について、作り物の本文を書きました{{{{{REFERENCE_KEY}}}}}。</p>"
        )
        if chapter_id == COVER_ID and section["id"] == "0.3":
            blocks.append(TOC_MARKER)  # 目次はプログラムが差し込む
        for i, point in enumerate(section.get("points", []), 1):
            if isinstance(point, dict) and (practice := point.get("practice")):
                blocks.append(
                    f"<p>{html.escape(practice['anchor'])}を確かめます。</p><!--material:{section['id']}:{i}:{practice['mode']}-->"
                )
        if index < len(figure_blocks):
            blocks.append(figure_blocks[index])
    blocks += figure_blocks[len(sections) :]
    chapter_dir = paths.chapter_dir(chapter_id)
    chapter_dir.mkdir(parents=True, exist_ok=True)
    paths.draft_path(chapter_id).write_text("\n".join(blocks) + "\n", encoding="utf-8")
    paths.references_path(chapter_id).write_text(
        "キー\t題\t発行元と日付\tURL\t確認日\t補足\n"
        f"{REFERENCE_KEY}\t作り物の資料\t作り物の発行元 2026\thttps://example.com/simulated\t2026-11-09\t\n",
        encoding="utf-8",
    )


def writer(options: SimulatedRequest, prompt: str, services: BookServices) -> dict[str, Any]:
    chapter_id = chapter_in(prompt)
    write_chapter(services, chapter_id)
    if chapter_id != COVER_ID and settings_of(services).verify_code:
        code = services.paths.code_dir / chapter_id
        code.mkdir(parents=True, exist_ok=True)
        (code / "example.py").write_text('print("作り物のコード")\n', encoding="utf-8")
        (code / "RUN_LOG.md").write_text("未実行（作り物）\n", encoding="utf-8")
    rewriting = [
        item
        for item in services.revisions.items()
        if item.kind == "rewrite" and item.status == "fixing" and chapter_id in item.pages
    ]
    if any("書き直せない" in item.problem for item in rewriting):
        draft = services.paths.draft_path(chapter_id)
        draft.write_text(draft.read_text(encoding="utf-8") + "<p>{{NO-SUCH-KEY}}</p>\n", "utf-8")
    candidates = []
    if chapter_id in ("ch01", "ch03"):
        value = "パイプライン" if chapter_id == "ch01" else "パイプ・ライン"
        candidates.append(
            {
                "kind": "用語",
                "subject": "pipeline の書き方",
                "value": value,
                "avoid": ["パイプ ライン"],
                "basis": "作り物の根拠",
            }
        )
    return {
        "summary": f"{chapter_id} の原稿・図・参考文献を書いた（作り物）",
        "decisions": [],
        "ledger_candidates": candidates,
        "plan_problems": [],
    }


def content_review(
    options: SimulatedRequest, prompt: str, services: BookServices
) -> dict[str, Any]:
    chapter_id = chapter_in(prompt)
    if "再検査" in prompt and "**再検査**" in prompt:
        return {
            "scope": "前の周の誤りと差分",
            "previous_error_checks": [
                {"previous_error": "節の説明が足りない", "fixed": True, "note": "直っていた"}
            ],
            "errors": [],
            "improvements": [],
            "limitations": "",
        }
    errors = []
    if chapter_id == "ch02":
        errors.append(
            {
                "location": "節 2.1",
                "problem": "説明が足りない",
                "reason": "設計書の書くことの 1 つ目がない",
                "fix": "1 段落足す",
            }
        )
    return {"scope": "章全体", "errors": errors, "improvements": [], "limitations": ""}


def citation_review(
    options: SimulatedRequest, prompt: str, services: BookServices
) -> dict[str, Any]:
    return {
        "scope": "章全体",
        "errors": [],
        "checked_sources": [
            {"key": REFERENCE_KEY, "claim": "作り物の主張", "result": "支えている"}
        ],
        "limitations": "",
    }


def code_verify(options: SimulatedRequest, prompt: str, services: BookServices) -> dict[str, Any]:
    chapter_id = chapter_in(prompt)
    file = f"code/{chapter_id}/example.py"
    first = not any(services.paths.rounds_dir(chapter_id).glob("*/verify.json"))
    failing = chapter_id == "ch01" and first
    log = services.paths.verify_dir / chapter_id / "example.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("作り物の失敗\n" if failing else "作り物のコード\n", encoding="utf-8")
    return {
        "runs": [
            {
                "command": f"python {file}",
                "files": [file],
                "exit_code": 1 if failing else 0,
                "mocked": "",
                "summary": "作り物の失敗" if failing else "作り物のコードが動いた",
                "log": log.relative_to(services.paths.root).as_posix(),
            }
        ],
        "not_executable": [],
        "problems": [],
        "environment": "作り物の Python",
    }


RESPONDERS = {
    "WriterReport": writer,
    CONTENT_REVIEW: content_review,
    CITATION_REVIEW: citation_review,
    CODE_VERIFY: code_verify,
}
