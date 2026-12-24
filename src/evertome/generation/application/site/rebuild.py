"""ページと CSS を一緒に作り直す（#82）。

CSS はページと図に出てくるクラスから作るので、ページだけ組み直すと、新しいクラスの見た目が
CSS にないことがある（コピーのボタンなど）。ページを組み直すところは、ここを通す。
章の検査（checks.check_chapter）は、ページ → CSS → 図の順に自分で作る。
"""

from evertome.generation.application.review.bibliography import rebuilt_errors
from evertome.generation.application.services import BookServices
from evertome.generation.application.site import listings, quality
from evertome.generation.application.site.pages import build_all_pages


def rebuild_site(services: BookServices) -> list[str]:
    """確定した設計書があれば、全ページと CSS を作り直す。CSS を作れなかった理由を返す。"""
    design = services.plan.latest_design()
    if design is None:
        return []
    pages = build_all_pages(
        services.paths, design["outline"], design.get("parts"), services.video_builder
    )
    issues = [p for _, errors in pages.values() for p in errors if p.startswith("教材 ")]
    return issues + services.renderer.build_stylesheet(services.paths)


def build_site_from_sources(services: BookServices) -> list[str]:
    """本のバージョンの写しから、サイトをまるごと作る（ページ・CSS・すべての図。#318）。

    site/ は記録に入らないので、写しには書き出しがない。図の PNG もここで描き直す。
    作れなかった理由を返す（ページを組めない本＝設計書がない本は、何も作らない）。
    """
    if services.plan.latest_design() is None:
        return []
    problems = rebuild_site(services) + quality.gaps(services.plan.latest_design() or {})
    if problems:
        return problems
    written = []
    for part in (services.plan.latest_design() or {}).get("parts", []):
        for detail in part["chapters"]:
            chapter = detail["chapter_id"]
            problems += quality.measure(
                services.paths, chapter, detail, services.renderer, release=True
            )
            if detail.get("listings") and not services.paths.draft_path(chapter).is_file():
                problems.append(f"教材 {chapter} 掲載コードのある章がありません")
            elif services.paths.draft_path(chapter).is_file():
                written.append(chapter)
                problems.extend(listings.verify(services.paths, chapter, detail, services.renderer))
    if problems:
        return problems
    figures_dir = services.paths.figures_dir
    figures = sorted(figures_dir.glob("fig-*.html")) if figures_dir.is_dir() else []
    problems.extend(services.renderer.render_figures(services.paths, figures))
    # 本の中の図を出典にできるため、画像の有無は PNG を作った後で確かめる。
    for chapter in written:
        problems.extend(rebuilt_errors(services.paths, chapter))
    return problems
