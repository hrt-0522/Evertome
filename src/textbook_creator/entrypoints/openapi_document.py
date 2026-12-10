"""API の約束（OpenAPI）の書き出し。

約束の正本はサーバーのコード（Pydantic の型）で、ここから api/openapi.json を書き出す。
CI は書き出し直して差がないかを確かめ（tests/entrypoints/api/test_openapi.py）、
Spectral と oasdiff で決まりと壊す変更を見張る（docs/design/api.md 3・7 節）。
"""

import json
import tempfile
from pathlib import Path
from typing import Any

REPOSITORY = Path(__file__).resolve().parents[3]  # textbook_creator のフォルダ
OPENAPI_PATH = REPOSITORY / "api" / "openapi.json"


def openapi_document() -> dict[str, Any]:
    """画面のサーバーと同じ組み立てで API を作り、OpenAPI を返す（本の置き場は一時フォルダ）。"""
    from textbook_creator.adapters.storage.library import Library
    from textbook_creator.entrypoints.api.app import create_app
    from textbook_creator.entrypoints.api.security import RequestGuard
    from textbook_creator.entrypoints.bootstrap import (
        make_access,
        make_backup_repositories,
        make_login,
        make_publisher,
        make_supervisor,
        open_book,
    )

    with tempfile.TemporaryDirectory() as books_dir:
        library = Library(Path(books_dir))
        app = create_app(
            library,
            make_supervisor(library),
            RequestGuard(8765),
            open_book=open_book,
            publisher=make_publisher(library.books_dir),
            agent_login=make_login(),
            backup_repositories=make_backup_repositories(),
            **make_access(library.books_dir),
        )
        return app.openapi()


def render_openapi(document: dict[str, Any]) -> str:
    """書き出す文字列（差が読みやすいよう、キーの順をそろえて字下げする）。"""
    return json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
