"""要件定義の対話で、ほかの本の確定した要件書の一覧と読む場所が、エージェントに渡る。"""

import time
from dataclasses import replace

from book_fixtures import REQUIREMENTS
from fastapi.testclient import TestClient

from evertome.entrypoints.api.app import create_app
from evertome.entrypoints.api.security import RequestGuard
from evertome.entrypoints.bootstrap import (
    make_delivery,
    make_login,
    make_supervisor,
    open_book,
)
from evertome.generation.adapters.claude.dialog import ClaudeDialog
from evertome.generation.adapters.claude.session import SessionOutcome
from evertome.generation.adapters.fake.backup import LocalBackupRepositories

from .conftest import AUTH, fake_access

HEADERS = {**AUTH, "Origin": "http://127.0.0.1:8765"}
REPLY = {"message": "読みました", "questions": [], "draft_patch": {}, "ready": False}


def test_the_answer_turn_passes_other_books_requirements(library):
    calls = []

    async def session(prompt, options, log_path):
        calls.append((prompt, options))
        return SessionOutcome("ok", log_path, "", "", structured_output=dict(REPLY))

    def open_book_with_fake_agent(root):
        return replace(open_book(root), dialog=ClaudeDialog(session))

    previous = library.create("前の資格本")
    open_book(previous.root).intake.commit(REQUIREMENTS)
    current = library.create("今の資格本")
    app = create_app(
        library,
        make_supervisor(library),
        RequestGuard(8765, extra_hosts=("testserver",)),
        poll_seconds=0.05,
        supervise=False,
        open_book=open_book_with_fake_agent,
        delivery=make_delivery(library.books_dir),
        agent_login=make_login(),
        backup_repositories=LocalBackupRepositories(library.books_dir.parent / "github"),
        **fake_access(library.books_dir),
    )
    with TestClient(app, headers=AUTH) as client:  # ワーカーはサーバーの中で動かす（#270）
        base = f"/api/v1/books/{current.id}/intake"
        client.get(base)
        response = client.post(
            f"{base}/turns", json={"answers": {}, "text": "前の本と同じ前提で"}, headers=HEADERS
        )
        assert response.status_code == 202, response.text
        for _ in range(100):
            if calls and not client.get(base).json()["busy"]:
                break
            time.sleep(0.05)

    prompt, options = calls[-1]
    version_path = previous.root / "requirements" / "versions" / "v001.json"
    # 本の名前は一覧に出す名前（ここでは要件書の題）
    name = library.get(previous.id).name
    assert f"- {name}（バージョン 1、" in prompt and f"Read で読む場所 {version_path}" in prompt
    assert options.add_dirs == [str(version_path.parent)]
