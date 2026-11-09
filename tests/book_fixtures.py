"""本のテストで使う、確定済みの要件書と、設計書を書き換える手伝い。"""

import json

from textbook_creator.book.workspace import BookPaths
from textbook_creator.engine.io import write_json_atomic

REQUIREMENTS = {
    "title": "AI エージェントの教科書",
    "theme": "AI エージェントを本番で動かす",
    "audience": "現場のエンジニア",
    "goals": ["ループを組める", "評価を作れる"],
    "in_scope": ["ループ", "道具", "評価"],
    "volume": "4 部 12 章",
    "style": "です・ます",
    "sources_policy": "公式ドキュメントを優先する",
    "done_definition": "全章が検査に合格したら",
}


def require_icons(paths: BookPaths, chapter_ids: list[str]) -> None:
    """設計書に「人が置く素材」を足す（計画が書いたことにする）。"""
    design_path = paths.design_versions()[-1]
    design = json.loads(design_path.read_text(encoding="utf-8"))
    design["outline"]["required_assets"] = [
        {
            "id": "aws-icons",
            "title": "AWS 公式アーキテクチャアイコン",
            "purpose": "構成図に使う",
            "source": "https://aws.amazon.com/architecture/icons/",
            "steps": ["最新のパッケージを取ってくる", "展開して SVG を置く"],
            "files": "**/*.svg",
            "chapters": chapter_ids,
        }
    ]
    write_json_atomic(design_path, design)
