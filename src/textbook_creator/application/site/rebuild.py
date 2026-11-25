"""ページと CSS を一緒に作り直す（#82）。

CSS はページと図に出てくるクラスから作るので、ページだけ組み直すと、新しいクラスの見た目が
CSS にないことがある（コピーのボタンなど）。ページを組み直すところは、ここを通す。
章の検査（checks.check_chapter）は、ページ → CSS → 図の順に自分で作る。
"""

from textbook_creator.application.services import BookServices
from textbook_creator.application.site.pages import build_all_pages


def rebuild_site(services: BookServices) -> list[str]:
    """確定した設計書があれば、全ページと CSS を作り直す。CSS を作れなかった理由を返す。"""
    design = services.plan.latest_design()
    if design is None:
        return []
    build_all_pages(services.paths, design["outline"])
    return services.renderer.build_stylesheet(services.paths)
