"""本 1 冊について画面が使うもの：一覧に出すまとめ、要件定義の対話、成果物（設計書を人が読む
Markdown にしたもの）、仕上げの確認。

本の一覧と book.json の読み書きは adapters/storage/library.py
（約束は domain/ports.py の BookCatalog）。
"""

import json
import re
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from textbook_creator.application.assets import asset_tasks
from textbook_creator.application.etags import etag_of_bytes
from textbook_creator.application.phases.requirements.spec import SPEC
from textbook_creator.application.phases.requirements.turn import (
    IntakeTurnRunner,
    OtherRequirements,
)
from textbook_creator.application.revisions import revision_summary
from textbook_creator.application.services import BookServices
from textbook_creator.application.versioning import record_version, requirements_message
from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.domain.book import Book
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.ports import BookCatalog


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


def plan_documents(services: BookServices) -> list[dict[str, Any]]:
    root = services.paths.root
    paths = BookPaths(root)
    store = services.plan
    documents = []
    design = store.latest_design()
    if design is not None:
        latest = services.files.design_versions()[-1]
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


def intake(
    services: BookServices,
    simulate: bool,
    other_requirements: Sequence[OtherRequirements] = (),
) -> IntakeTurnRunner:
    """要件定義の対話。simulate は book.json の simulate（作り物の本）。

    other_requirements は、対話のターンでエージェントに渡す、ほかの本の確定した要件書。
    """
    return IntakeTurnRunner(
        SPEC,
        services.intake,
        services.dialog,
        simulate=simulate,
        resources=services.resources,
        other_requirements=other_requirements,
    )


def other_requirements(
    catalog: BookCatalog, open_book: Callable[[Path], BookServices], book: Book
) -> list[OtherRequirements]:
    """ほかの本（作り物の本は除く）の、確定した要件書の最新のバージョン。並びは本の一覧と同じ。"""
    found = []
    for other in catalog.books():
        if other.id == book.id or other.simulate:
            continue
        versions = open_book(other.root).intake.versions()
        if versions:
            latest = versions[-1]
            found.append(
                OtherRequirements(other.name, latest.number, latest.path, latest.committed_at)
            )
    return found


def commit_requirements(services: BookServices, simulate: bool) -> dict[str, Any]:
    """要件書のバージョンを確定し、本のバージョンの記録に残す（#86）。

    検査を通っていなければ ValueError。
    """
    version = intake(services, simulate).commit()
    record_version(services, requirements_message(version["number"]))
    return version


def progress_summary(services: BookServices) -> dict[str, Any] | None:
    """画面に出す、実行フェーズの進み具合（なければ None）。"""
    paths = services.paths
    progress = services.progress.progress()
    if progress is None:
        return None
    return {
        "design_version": progress.design_version,
        "counts": progress.counts(),
        "waiting": progress.waiting_count(),
        "chapters": [
            {
                "id": chapter.id,
                "title": chapter.title,
                "part_id": chapter.part_id,
                "status": chapter.status,
                "status_label": chapter.status_label,
                "attempts": chapter.attempts,
                "note": chapter.note,
                "waiting_for": chapter.waiting_for,
                "page": paths.published_page_path(chapter.id).exists(),
            }
            for chapter in progress.chapters
        ],
        # 表紙の本文（#80）。章の数には入れない
        "cover": {
            "status": progress.cover.status,
            "status_label": progress.cover.status_label,
            "attempts": progress.cover.attempts,
            "note": progress.cover.note,
            "written": paths.draft_path(progress.cover.id).exists(),
        },
        "site": (paths.site_dir / "index.html").exists(),
        "conflicts": paths.conflicts_path.exists(),
    }


def book_summary(services: BookServices, book: Book) -> dict[str, Any]:
    """本の一覧と本の画面に出す、本 1 冊のまとめ（ループの状態は見回りが足す）。"""
    return {
        "book": book.to_json(),
        "intake": SPEC.to_json(),
        "writing": progress_summary(services),
        "assets": asset_tasks(services),
        "revisions": revision_summary(services),
        "finish": services.finish.state() or None,
        "settings": book_settings(services),
        "etag": book_etag(services.paths),
    }


def book_etag(paths: BookPaths) -> str:
    """book.json の今の印（HTTP の ETag の形。引用符で囲む）。直すときに、読んだあとに
    ほかで直されていないかを確かめるのに使う（application/book_settings.py。#144）。"""
    content = paths.meta_path.read_bytes() if paths.meta_path.exists() else b""
    return etag_of_bytes(content)


def book_settings(services: BookServices) -> dict[str, Any]:
    """本ごとの切り替え（book.json）と、その印。

    verify_code：章のコードを検証役が動かして確かめるか（#68）。verify_domains：検証役が取りに
    行ってよいデータの置き場（#91）。auto_revise：採用した修正項目を自動で直すか。
    publish_slug：公開用の名前（#74）。
    """
    meta = read_json(services.paths.meta_path) or {}
    return {
        "verify_code": bool(meta.get("verify_code", False)),
        "verify_domains": list(meta.get("verify_domains", [])),
        "auto_revise": bool(meta.get("auto_revise", True)),
        "publish_slug": str(meta.get("publish_slug", "")),
        "etag": book_etag(services.paths),
    }


def set_verify_code(services: BookServices, enabled: bool) -> None:
    """コードの検証を入れるか切るか。次の章の周から効く（合格した章は検証し直さない）。"""
    meta = read_json(services.paths.meta_path) or {}
    write_json_atomic(services.paths.meta_path, {**meta, "verify_code": enabled})


DOMAIN = re.compile(r"(\*\.)?[a-z0-9-]+(\.[a-z0-9-]+)+")


def clean_domains(domains: list[str]) -> list[str]:
    """ドメインの一覧を整える。正しくない書き方があれば ValueError。"""
    cleaned = list(dict.fromkeys(domain.strip().lower() for domain in domains if domain.strip()))
    wrong = [domain for domain in cleaned if not DOMAIN.fullmatch(domain)]
    if wrong:
        raise ValueError(
            "ドメインの書き方が正しくない："
            + "、".join(wrong)
            + "（例：www.aozora.gr.jp。https:// やパスは付けない）"
        )
    return cleaned


def set_verify_domains(services: BookServices, domains: list[str]) -> list[str]:
    """検証役が取りに行ってよいデータの置き場（ドメイン）を決める（#91）。

    学習データの配布元など。パッケージの置き場はいつも許すので、ここには書かない。
    正しくない書き方があれば ValueError（何も変えない）。
    """
    cleaned = clean_domains(domains)
    meta = read_json(services.paths.meta_path) or {}
    write_json_atomic(services.paths.meta_path, {**meta, "verify_domains": cleaned})
    return cleaned


def finish_view(services: BookServices) -> dict[str, Any]:
    """仕上げの確認の画面：仕上げの状態と報告、仕上げエージェントが直した差分。"""
    diff_path = services.paths.finish_dir / "changes.diff"
    return {
        **(services.finish.summary() or {"state": {}, "report": None}),
        "diff": diff_path.read_text(encoding="utf-8") if diff_path.exists() else "",
    }
