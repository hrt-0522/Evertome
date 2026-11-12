"""本 1 冊について画面が使うもの：要件定義の対話と、成果物（設計書を人が読む Markdown にしたもの）。

本の一覧と book.json の読み書きは adapters/storage/library.py。
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from textbook_creator.adapters.storage.library import Book
from textbook_creator.adapters.storage.plan import PlanStore
from textbook_creator.application.phases.requirements.spec import SPEC
from textbook_creator.application.phases.requirements.turn import IntakeTurnRunner
from textbook_creator.domain.layout import BookPaths


def updated_at(path: Path) -> str | None:
    if not path.exists():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat(timespec="seconds")


def cell(text: str) -> str:
    return text.replace("|", "／").replace("\n", " ")


def design_markdown(design: dict[str, Any], frozen: bool) -> str:
    outline = design["outline"]
    details = {
        chapter["chapter_id"]: chapter
        for part in design.get("parts", [])
        for chapter in part.get("chapters", [])
    }
    titles = {c["id"]: c["title"] for p in outline["parts"] for c in p["chapters"]}
    lines = [f"# {outline['title']}", ""]
    if frozen:
        lines.append(
            f"設計書 v{design['version']:03d}"
            f"（要件書 v{design.get('requirements_version', 0):03d} から作成）"
        )
    else:
        lines.append("計画中（まだ確定していない）")
    lines += [
        "",
        outline["summary"],
        "",
        "## 目次",
        "",
        "| 部 | 章 | 題 | 節 | 図 |",
        "|---|---|---|---|---|",
    ]
    for part in outline["parts"]:
        for chapter in part["chapters"]:
            detail = details.get(chapter["id"], {})
            lines.append(
                f"| {part['id']} | {chapter['id']} | {cell(chapter['title'])} "
                f"| {len(detail.get('sections', [])) or '—'} "
                f"| {len(detail.get('figures', [])) or '—'} |"
            )
    for part in outline["parts"]:
        lines += ["", f"## {part['title']}", "", f"**読み終えるとできること**：{part['goal']}"]
        for chapter in part["chapters"]:
            detail = details.get(chapter["id"])
            lines += ["", f"### {chapter['id']}　{chapter['title']}", "", chapter["scope"]]
            if chapter.get("out_of_scope"):
                lines += ["", f"**扱わない**：{chapter['out_of_scope']}"]
            if chapter.get("depends_on"):
                names = "、".join(f"{d}（{titles.get(d, '?')}）" for d in chapter["depends_on"])
                lines += ["", f"**先に読む章**：{names}"]
            if detail is None:
                lines += ["", "_細分化はまだ_"]
                continue
            lines += ["", "**節**", ""]
            for section in detail["sections"]:
                lines.append(f"- **{section['id']} {section['title']}**")
                lines += [f"  - {point}" for point in section["points"]]
            if detail.get("figures"):
                lines += ["", "**図**", ""]
                lines += [f"- {f['id']}　{f['title']}：{f['purpose']}" for f in detail["figures"]]
            if detail.get("code"):
                lines += ["", "**コード**", ""]
                lines += [f"- {c['id']}　{c['title']}：{c['purpose']}" for c in detail["code"]]
            lines += ["", "**合格の条件**", ""]
            lines += [f"- {item}" for item in detail["acceptance"]]
            if chapter.get("key_sources"):
                lines += ["", "**根拠にする資料**", ""]
                lines += [f"- {source}" for source in chapter["key_sources"]]
    if outline.get("glossary"):
        lines += ["", "## 用語", "", "| 用語 | 意味 | 最初に定義する章 |", "|---|---|---|"]
        lines += [
            f"| {cell(t['term'])} | {cell(t['definition'])} | {t['first_chapter']} |"
            for t in outline["glossary"]
        ]
    if outline.get("conventions"):
        lines += ["", "## 本全体の決まり", ""]
        lines += [f"- {item}" for item in outline["conventions"]]
    if outline.get("required_assets"):
        lines += ["", "## 人が置く素材", ""]
        for asset in outline["required_assets"]:
            lines += [
                f"- **{asset['title']}**（assets/{asset['id']}/、使う章："
                f"{'、'.join(asset['chapters'])}）：{asset['purpose']}。入手先：{asset['source']}"
            ]
    return "\n".join(lines) + "\n"


def reviews_markdown(paths: BookPaths) -> str | None:
    files = sorted((paths.design_dir / "reviews").glob("round-*.json"))
    if not files:
        return None
    lines = ["# 計画レビュー", ""]
    for path in files:
        review = json.loads(path.read_text(encoding="utf-8"))
        errors, improvements = review.get("errors", []), review.get("improvements", [])
        verdict = "合格" if not errors else f"誤り {len(errors)} 件"
        lines += [f"## {review.get('round')} 周目：{verdict}", "", review.get("summary", "")]
        if errors:
            lines += ["", "**誤り**（直さないと実行で問題になる）", ""]
            lines += [
                f"- [{e['target']}] {e['location']}：{e['problem']}  \n  直し方：{e['fix']}"
                for e in errors
            ]
        if improvements:
            lines += ["", "**改善**（合否には関わらない）", ""]
            lines += [f"- {item}" for item in improvements]
        lines.append("")
    return "\n".join(lines)


def plan_documents(root: Path) -> list[dict[str, Any]]:
    paths = BookPaths(root)
    store = PlanStore(paths)
    documents = []
    design = store.latest_design()
    if design is not None:
        latest = paths.design_versions()[-1]
        documents.append(
            {
                "id": "design",
                "title": "設計書",
                "markdown": design_markdown(design, True),
                "updated_at": updated_at(latest),
            }
        )
    elif (outline := store.outline()) is not None:
        working = {
            "outline": outline.model_dump(),
            "parts": [d.model_dump() for d in store.details()],
        }
        documents.append(
            {
                "id": "design",
                "title": "設計書（計画中）",
                "markdown": design_markdown(working, False),
                "updated_at": updated_at(paths.outline_path),
            }
        )
    if paths.issues_path.exists():
        documents.append(
            {
                "id": "issues",
                "title": "決めきれなかったこと",
                "markdown": paths.issues_path.read_text(encoding="utf-8"),
                "updated_at": updated_at(paths.issues_path),
            }
        )
    if (reviews := reviews_markdown(paths)) is not None:
        documents.append(
            {
                "id": "reviews",
                "title": "計画レビュー",
                "markdown": reviews,
                "updated_at": updated_at(paths.design_dir / "reviews"),
            }
        )
    return documents


def intake(book: Book) -> IntakeTurnRunner:
    """要件定義の対話（もとは Book.intake()）。"""
    return IntakeTurnRunner(SPEC, book.intake_store(), simulate=book.simulate)


def documents(book: Book) -> list[dict[str, Any]]:
    """画面の「成果物」に出すもの（もとは Book.documents()）。"""
    return plan_documents(book.root)
