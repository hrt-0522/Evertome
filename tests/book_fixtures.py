"""本のテストで使う、確定済みの要件書と、設計書を書き換える手伝い、小さな本を作る手伝い。"""

import json
from pathlib import Path

from textbook_creator.adapters.storage.book_files import BookFileStore
from textbook_creator.common.files import write_json_atomic
from textbook_creator.domain.layout import BookPaths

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
    design_path = BookFileStore(paths).design_versions()[-1]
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


REFERENCES_HEADER = "キー\t題\t発行元と日付\tURL\t確認日\t補足\n"


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_two_chapter_book(root: Path) -> BookPaths:
    """設計書と原稿だけの 2 章の本（修正フェーズのテスト用）。

    ch01 と ch02 で同じ出典のキー DOC が別の URL を指し、ch02 には番号のない見出しがある。
    """
    paths = BookPaths(root)
    outline = {
        "title": "本",
        "summary": "",
        "parts": [
            {
                "id": "p1",
                "title": "第 1 部",
                "goal": "",
                "chapters": [
                    {"id": "ch01", "title": "一", "scope": ""},
                    {"id": "ch02", "title": "二", "scope": ""},
                ],
            }
        ],
        "appendices": [{"id": "appA", "title": "付録"}],
    }
    write_json_atomic(
        paths.design_dir / "v001.json",
        {"version": 1, "requirements_version": 1, "outline": outline, "parts": []},
    )
    write_text(paths.draft_path("ch01"), '<h2 id="s1-1">1.1　題</h2><p>本文{{DOC}}。</p>')
    write_text(
        paths.references_path("ch01"),
        REFERENCES_HEADER + "DOC\t資料\t発行元\thttps://a.example\t2026-11-09\n",
    )
    write_text(paths.draft_path("ch02"), "<h2>番号のない見出し</h2><p>本文{{DOC}}。</p>")
    write_text(
        paths.references_path("ch02"),
        REFERENCES_HEADER + "DOC\t資料\t発行元\thttps://b.example\t2026-11-09\n",
    )
    return paths
