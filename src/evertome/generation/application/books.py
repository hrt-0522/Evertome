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
from typing import Any, Literal

from evertome.common.etags import etag_of_bytes
from evertome.generation.application.assets import asset_tasks
from evertome.generation.application.phases.requirements.spec import SPEC
from evertome.generation.application.phases.requirements.turn import (
    IntakeTurnRunner,
    OtherRequirements,
)
from evertome.generation.application.revisions import revision_summary
from evertome.generation.application.services import BookServices, settings_of
from evertome.generation.application.versioning import record_version, requirements_message
from evertome.generation.domain.book import Book
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ports import BookCatalog


def updated_at(path: Path) -> str | None:
    if not path.exists():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat(timespec="seconds")


def cell(text: str) -> str:
    return text.replace("|", "／").replace("\n", " ")


DocumentLanguage = Literal["ja", "en"]

# 計画の文書を人が読む Markdown にするときの言葉（#460、ADR 0081）。本の中身（題・範囲・
# 合格の条件など）は本の言語のまま
DOCUMENT_WORDS: dict[DocumentLanguage, dict[str, str]] = {
    "ja": {
        "frozen": "設計書 v{version:03d}（要件書 v{requirements:03d} から作成）",
        "planning": "計画中（まだ確定していない）",
        "contents": "目次",
        "table": "| 部 | 章 | 題 | 節 | 図 |",
        "goal": "**読み終えるとできること**：{goal}",
        "out_of_scope": "**扱わない**：{text}",
        "depends_on": "**先に読む章**：{names}",
        "depends_on_item": "{id}（{title}）",
        "separator": "、",
        "not_detailed": "_細分化はまだ_",
        "sections": "**節**",
        "figures": "**図**",
        "code": "**コード**",
        "item": "- {id}　{title}：{purpose}",
        "acceptance": "**合格の条件**",
        "sources": "**根拠にする資料**",
        "glossary": "用語",
        "glossary_table": "| 用語 | 意味 | 最初に定義する章 |",
        "conventions": "本全体の決まり",
        "assets": "人が置く素材",
        "asset": "- **{title}**（assets/{id}/、使う章：{chapters}）：{purpose}。入手先：{source}",
        "reviews": "計画レビュー",
        "review_passed": "合格",
        "review_errors": "誤り {count} 件",
        "review_round": "## {round} 周目：{verdict}",
        "review_error_head": "**誤り**（直さないと実行で問題になる）",
        "review_error": "- [{target}] {location}：{problem}  \n  直し方：{fix}",
        "review_improvements": "**改善**（合否には関わらない）",
        "design": "設計書",
        "design_planning": "設計書（計画中）",
        "issues": "決めきれなかったこと",
    },
    "en": {
        "frozen": "Design doc v{version:03d} (from requirements v{requirements:03d})",
        "planning": "Planning (not finalized yet)",
        "contents": "Contents",
        "table": "| Part | Chapter | Title | Sections | Figures |",
        "goal": "**After reading, readers can**: {goal}",
        "out_of_scope": "**Out of scope**: {text}",
        "depends_on": "**Read first**: {names}",
        "depends_on_item": "{id} ({title})",
        "separator": ", ",
        "not_detailed": "_Not detailed yet_",
        "sections": "**Sections**",
        "figures": "**Figures**",
        "code": "**Code**",
        "item": "- {id}  {title}: {purpose}",
        "acceptance": "**Acceptance criteria**",
        "sources": "**Sources to rely on**",
        "glossary": "Glossary",
        "glossary_table": "| Term | Meaning | First defined in |",
        "conventions": "Rules for the whole book",
        "assets": "Assets a person provides",
        "asset": (
            "- **{title}** (assets/{id}/, used in: {chapters}): {purpose}. Get it from: {source}"
        ),
        "reviews": "Plan reviews",
        "review_passed": "passed",
        "review_errors": "{count} error(s)",
        "review_round": "## Round {round}: {verdict}",
        "review_error_head": "**Errors** (cause problems while writing unless fixed)",
        "review_error": "- [{target}] {location}: {problem}  \n  Fix: {fix}",
        "review_improvements": "**Improvements** (do not affect pass or fail)",
        "design": "Design doc",
        "design_planning": "Design doc (planning)",
        "issues": "Open questions",
    },
}


def design_markdown(design: dict[str, Any], frozen: bool, language: DocumentLanguage = "ja") -> str:
    words = DOCUMENT_WORDS[language]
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
            words["frozen"].format(
                version=design["version"], requirements=design.get("requirements_version", 0)
            )
        )
    else:
        lines.append(words["planning"])
    lines += [
        "",
        outline["summary"],
        "",
        f"## {words['contents']}",
        "",
        words["table"],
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
        lines += ["", f"## {part['title']}", "", words["goal"].format(goal=part["goal"])]
        for chapter in part["chapters"]:
            detail = details.get(chapter["id"])
            lines += ["", f"### {chapter['id']}　{chapter['title']}", "", chapter["scope"]]
            if chapter.get("out_of_scope"):
                lines += ["", words["out_of_scope"].format(text=chapter["out_of_scope"])]
            if chapter.get("depends_on"):
                names = words["separator"].join(
                    words["depends_on_item"].format(id=d, title=titles.get(d, "?"))
                    for d in chapter["depends_on"]
                )
                lines += ["", words["depends_on"].format(names=names)]
            if detail is None:
                lines += ["", words["not_detailed"]]
                continue
            lines += ["", words["sections"], ""]
            for section in detail["sections"]:
                lines.append(f"- **{section['id']} {section['title']}**")
                for point in section["points"]:
                    if isinstance(point, str):
                        lines.append(f"  - {point}")
                    else:
                        kinds = ", ".join(point["kinds"]) or "文章"
                        if practice := point.get("practice"):
                            kinds += f" / {practice['mode']}（{practice['action']}"
                            kinds += f" → {practice['observe']}）"
                        if stage := point.get("stage"):
                            knobs = "・".join(c["label"] for c in stage["controls"])
                            kinds += f" / 動く図「{stage['title']}」"
                            kinds += f"（つまみ：{knobs}）" if knobs else ""
                        lines.append(
                            f"  - {point['topic']}（{point['goal']}）{kinds}："
                            f"{point['reason']}。代替：{point['fallback']}"
                        )
            if detail.get("figures"):
                lines += ["", words["figures"], ""]
                lines += [words["item"].format(**f) for f in detail["figures"]]
            if detail.get("code"):
                lines += ["", words["code"], ""]
                lines += [words["item"].format(**c) for c in detail["code"]]
            lines += ["", words["acceptance"], ""]
            lines += [f"- {item}" for item in detail["acceptance"]]
            if chapter.get("key_sources"):
                lines += ["", words["sources"], ""]
                lines += [f"- {source}" for source in chapter["key_sources"]]
    if outline.get("glossary"):
        lines += ["", f"## {words['glossary']}", "", words["glossary_table"], "|---|---|---|"]
        lines += [
            f"| {cell(t['term'])} | {cell(t['definition'])} | {t['first_chapter']} |"
            for t in outline["glossary"]
        ]
    if outline.get("conventions"):
        lines += ["", f"## {words['conventions']}", ""]
        lines += [f"- {item}" for item in outline["conventions"]]
    if outline.get("required_assets"):
        lines += ["", f"## {words['assets']}", ""]
        for asset in outline["required_assets"]:
            lines.append(
                words["asset"].format(
                    title=asset["title"],
                    id=asset["id"],
                    chapters=words["separator"].join(asset["chapters"]),
                    purpose=asset["purpose"],
                    source=asset["source"],
                )
            )
    return "\n".join(lines) + "\n"


def reviews_markdown(paths: BookPaths, language: DocumentLanguage = "ja") -> str | None:
    words = DOCUMENT_WORDS[language]
    files = sorted((paths.design_dir / "reviews").glob("round-*.json"))
    if not files:
        return None
    lines = [f"# {words['reviews']}", ""]
    for path in files:
        review = json.loads(path.read_text(encoding="utf-8"))
        errors, improvements = review.get("errors", []), review.get("improvements", [])
        verdict = (
            words["review_passed"]
            if not errors
            else words["review_errors"].format(count=len(errors))
        )
        lines += [
            words["review_round"].format(round=review.get("round"), verdict=verdict),
            "",
            review.get("summary", ""),
        ]
        if errors:
            lines += ["", words["review_error_head"], ""]
            lines += [words["review_error"].format(**e) for e in errors]
        if improvements:
            lines += ["", words["review_improvements"], ""]
            lines += [f"- {item}" for item in improvements]
        lines.append("")
    return "\n".join(lines)


def plan_documents(
    services: BookServices, language: DocumentLanguage = "ja"
) -> list[dict[str, Any]]:
    """計画の文書。language は見出しや決まった文の言語（本の中身は本の言語のまま。#460）。"""
    words = DOCUMENT_WORDS[language]
    paths = services.paths
    store = services.plan
    documents = []
    design = store.latest_design()
    if design is not None:
        latest = services.files.design_versions()[-1]
        documents.append(
            {
                "id": "design",
                "title": words["design"],
                "markdown": design_markdown(design, True, language),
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
                "title": words["design_planning"],
                "markdown": design_markdown(working, False, language),
                "updated_at": updated_at(paths.outline_path),
            }
        )
    if paths.issues_path.exists():
        documents.append(
            {
                "id": "issues",
                "title": words["issues"],
                "markdown": paths.issues_path.read_text(encoding="utf-8"),
                "updated_at": updated_at(paths.issues_path),
            }
        )
    if (reviews := reviews_markdown(paths, language)) is not None:
        documents.append(
            {
                "id": "reviews",
                "title": words["reviews"],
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
                "note_code": chapter.note_code or None,
                "note_values": chapter.note_values,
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
            "note_code": progress.cover.note_code or None,
            "note_values": progress.cover.note_values,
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


def unreadable_summary(services: BookServices, book: Book, reason: str) -> dict[str, Any]:
    """記録を読めない本の、一覧に出すまとめ（book.json の中身と理由だけ）。"""
    return {
        "book": book.to_json(),
        "intake": SPEC.to_json(),
        "writing": None,
        "assets": [],
        "revisions": None,
        "finish": None,
        "settings": book_settings(services),
        "error": reason,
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
    meta = settings_of(services)
    return {
        "sources": meta.sources.model_dump(mode="json") if meta.sources else None,
        "verify_code": meta.verify_code,
        "verify_domains": list(meta.verify_domains),
        "auto_revise": meta.auto_revise,
        "publish_slug": meta.publish_slug,
        "etag": book_etag(services.paths),
    }


def set_verify_code(services: BookServices, enabled: bool) -> None:
    """コードの検証を入れるか切るか。次の章の周から効く（合格した章は検証し直さない）。"""
    services.meta.update(verify_code=enabled)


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
    services.meta.update(verify_domains=cleaned)
    return cleaned


def finish_view(services: BookServices) -> dict[str, Any]:
    """仕上げの確認の画面：仕上げの状態と報告、仕上げエージェントが直した差分。"""
    diff_path = services.paths.finish_dir / "changes.diff"
    return {
        **(services.finish.summary() or {"state": {}, "report": None}),
        "diff": diff_path.read_text(encoding="utf-8") if diff_path.exists() else "",
    }
