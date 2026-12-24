"""許可された原文から引用中心の章を組版する。検査時は原文から再構成する。"""

import hashlib
import html
import re
import unicodedata
from datetime import date
from typing import Any

from evertome.generation.application.checks import chapter_plan
from evertome.generation.application.services import BookServices
from evertome.generation.domain.design import TOC_MARKER, page_number
from evertome.generation.domain.layout import COVER_ID, figure_number
from evertome.generation.domain.review.references import source_uri
from evertome.generation.domain.sources import Evidence


def identifier(hit: Evidence) -> str:
    key = (hit.route.model_dump_json(), hit.document, hit.version, hit.location, hit.quote)
    return "SRC-" + hashlib.sha256(repr(key).encode()).hexdigest()[:16]


def reference(hit: Evidence, day: str) -> str:
    uri = hit.document if hit.route.kind == "web" else source_uri(identifier(hit))
    return "\t".join(
        [
            identifier(hit),
            hit.document,
            hit.route.target + " " + hit.version,
            uri,
            day,
            hit.location,
        ]
    )


def compose(
    services: BookServices, chapter: str, hits: list[Evidence], day: str
) -> tuple[str, str, dict[str, str]]:
    design = services.plan.latest_design()
    assert design is not None
    plan = chapter_plan(design, chapter)
    number = figure_number(chapter)
    shown = page_number(design["outline"], chapter)
    blocks = []
    figures = {}
    sections = plan.detail.get("sections") or [{"id": f"{shown}.1", "title": "本文"}]
    for i, section in enumerate(sections):
        label = html.escape(section["id"])
        title = html.escape(section["title"])
        blocks.append(
            f'<h2 id="s{label.replace(".", "-")}" class="mt-12 text-[22px] font-bold">'
            f"{label}　{title}</h2>"
        )
        if chapter == COVER_ID and label == "0.3":
            blocks.append(TOC_MARKER)
        for hit in hits[i :: len(sections)]:
            quote = html.escape(hit.quote).replace("{", "&#123;").replace("}", "&#125;")
            blocks.append(f"<p>「{quote}」{{{{{identifier(hit)}}}}}</p>")
        if hits:
            for number_in_section, point in enumerate(section.get("points", []), 1):
                if isinstance(point, dict) and (practice := point.get("practice")):
                    blocks.append(
                        f"<p>{html.escape(practice['anchor'])}について、引用と比べてください。</p><!--material:{label}:{number_in_section}:{practice['mode']}-->"
                    )
                elif isinstance(point, dict) and point.get("kinds"):
                    blocks.append(f"<!--material:{label}:{number_in_section}-->")
        if hits and i >= len(hits):
            hit = hits[i % len(hits)]
            blocks.append(
                f"<p>原文の確認箇所：{html.escape(hit.document)} "
                f"（{html.escape(hit.location)}）{{{{{identifier(hit)}}}}}</p>"
            )
        if not hits:
            blocks.append("<p>根拠不足のため追記を保留。</p>")
    for i, spec in enumerate(plan.detail.get("figures") or [{"title": "資料の対応"}], 1):
        name = f"fig-{number}-{i:02d}_sources"
        title = html.escape(spec["title"])
        labels = "".join(
            f"<li>{html.escape(h.document)} · {html.escape(h.location)}</li>" for h in hits
        )
        figures[name] = (
            '<!doctype html><html lang="ja"><head><meta charset="utf-8">'
            '<link rel="stylesheet" href="../site/assets/book.css"></head>'
            '<body class="m-0 h-[720px] w-[1280px] overflow-hidden bg-white font-sans text-ink">'
            f'<div class="relative h-[720px] w-[1280px]" role="img" aria-label="{title}">'
            f'<div class="node-main absolute left-[440px] top-[200px] w-[400px] text-[18px]">'
            f"{title}<ol>{labels}</ol></div></div></body></html>"
        )
        blocks.append(
            f'<figure><img src="../images/{name}.png" width="1280" height="720" alt="{title}">'
            f"<figcaption>図 {shown}-{i}：{title}</figcaption></figure>"
        )
    refs = ["キー\t題\t発行元と日付\tURL\t確認日\t補足", *(reference(h, day) for h in hits)]
    return "\n".join(blocks) + "\n", "\n".join(refs) + "\n", figures


def write(services: BookServices, chapter: str, hits: list[Evidence]) -> dict[str, Any]:
    paths = services.paths
    draft, refs, figures = compose(services, chapter, hits, date.today().isoformat())
    paths.chapter_dir(chapter).mkdir(parents=True, exist_ok=True)
    paths.figures_dir.mkdir(parents=True, exist_ok=True)
    for name, body in figures.items():
        (paths.figures_dir / f"{name}.html").write_text(body, encoding="utf8")
    paths.draft_path(chapter).write_text(draft, encoding="utf8")
    paths.references_path(chapter).write_text(refs, encoding="utf8")
    return {"summary": f"{chapter} で原文 {len(hits)} 件を引用" if hits else "根拠不足・要確認"}


def compare(
    services: BookServices, chapter: str, hits: list[Evidence], reason: str = ""
) -> dict[str, Any]:
    paths = services.paths
    try:
        refs = paths.references_path(chapter).read_text(encoding="utf8")
        day = date.fromisoformat(refs.splitlines()[1].split("\t")[4]).isoformat()
        draft, expected, figures = compose(services, chapter, hits, day)
        same = (
            refs == expected
            and paths.draft_path(chapter).read_text(encoding="utf8") == draft
            and all(
                (paths.figures_dir / f"{k}.html").read_text(encoding="utf8") == v
                for k, v in figures.items()
            )
        )
    except (OSError, ValueError, IndexError):
        same = False
    if not hits:
        reason = reason or "根拠不足"
    elif not same:
        reason = reason or "原文・版・本文の不一致"
    errors = (
        [
            {
                "location": chapter,
                "problem": reason,
                "reason": "許可された原文で確定できません",
                "fix": "資料を確認し再執筆してください",
            }
        ]
        if reason
        else []
    )
    return {
        "scope": chapter,
        "errors": errors,
        "limitations": reason,
        "checked_sources": [
            {"key": identifier(h), "claim": h.location, "result": "支えている"} for h in hits
        ]
        if not errors
        else [],
    }


def combined(hits: list[Evidence]) -> bool:
    return len({h.quote for h in hits}) > 1


def conflicting_values(hits: list[Evidence]) -> bool:
    """数値だけ異なる同じ回答は、検査役が補完と誤認しても通さない。"""
    answers: dict[tuple[str, str], str] = {}
    for hit in hits:
        text = unicodedata.normalize("NFKC", hit.quote).strip()
        match = re.fullmatch(r"(.*?(?:は|が|=|:|is |are ))\s*([+-]?\d+(?:\.\d+)?)\s*(.*)", text)
        if match:
            subject, value, rest = match.groups()
            if answers.setdefault((subject, rest), value) != value:
                return True
    return False


def review(
    services: BookServices, chapter: str, hits: list[Evidence], reason: str = ""
) -> dict[str, Any]:
    """合格記録・再開時は現在の原文と直近の独立検査の両方が必要。"""
    report = compare(services, chapter, hits, reason)
    if report["errors"] or not combined(hits):
        return report
    saved = services.chapter_rounds.latest_round_file(chapter, "citations")
    if (
        saved
        and saved.get("passed") is True
        and not saved.get("limitations")
        and not saved.get("errors")
        and saved.get("scope") == approval_scope(services, chapter, hits)
        and saved.get("checked_sources") == report["checked_sources"]
    ):
        return report
    return compare(services, chapter, hits, "複数の資料の整合性を要確認")


def approval_scope(services: BookServices, chapter: str, hits: list[Evidence]) -> str:
    design = services.plan.latest_design()
    assert design is not None
    plan = chapter_plan(design, chapter)
    digest = hashlib.sha256(
        repr((chapter, plan.chapter, plan.detail, [identifier(h) for h in hits])).encode()
    ).hexdigest()
    return f"{chapter} 補完関係を確認 {digest}"
