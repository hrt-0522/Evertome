"""要件定義の資料：置く・外す・エージェントに渡す（#71）。"""

from pathlib import Path

import pytest
from pdf_fixtures import make_pdf

from evertome.generation.adapters.claude.dialog import ClaudeDialog
from evertome.generation.adapters.claude.session import SessionOutcome
from evertome.generation.adapters.storage.conversations import IntakeStore
from evertome.generation.adapters.storage.resources import ResourceStore
from evertome.generation.application.phases.requirements import turn
from evertome.generation.application.phases.requirements.model import IntakeSpec
from evertome.generation.application.phases.requirements.turn import IntakeTurnRunner

SCHEMA = {
    "type": "object",
    "properties": {"audience": {"type": "string", "title": "読者"}},
    "required": ["audience"],
}

REPLY = {"message": "読みました", "questions": [], "draft_patch": {}, "ready": False}


class FakeSession:
    def __init__(self) -> None:
        self.calls: list[tuple[str, object]] = []

    async def __call__(self, prompt, options, log_path: Path) -> SessionOutcome:
        self.calls.append((prompt, options))
        return SessionOutcome("ok", log_path, "", "", structured_output=dict(REPLY))


def runner(tmp_path: Path, session: FakeSession | None = None) -> IntakeTurnRunner:
    spec = IntakeSpec(title="要件書", schema=SCHEMA, instructions="要件を聞く")
    return IntakeTurnRunner(
        spec,
        IntakeStore(tmp_path),
        dialog=ClaudeDialog(session) if session else None,
        resources=ResourceStore(tmp_path),
    )


def test_placing_a_file_is_recorded_in_the_conversation_and_listed(tmp_path):
    intake = runner(tmp_path)
    state = intake.add_resource("guide.pdf", make_pdf(["Exam Guide Version 1.1"]))

    assert state.conversation[-1] == {
        **state.conversation[-1],
        "role": "system",
        "text": "資料を置きました：guide.pdf（PDF・1 ページを文字に起こしました）",
    }
    [listed] = state.to_json()["resources"]
    assert (listed["name"], listed["readable"], listed["pages"]) == ("guide.pdf", True, 1)


def test_an_unreadable_file_is_placed_and_says_so(tmp_path):
    state = runner(tmp_path).add_resource("book.docx", b"PK\x03\x04\x00\x00")
    assert "book.docx（そのほか・読めません" in state.conversation[-1]["text"]
    assert state.to_json()["resources"][0]["readable"] is False


def test_removing_a_file(tmp_path):
    intake = runner(tmp_path)
    intake.add_resource("old.pdf", make_pdf(["Version 1.0"]))
    state = intake.remove_resource("old.pdf")
    assert state.conversation[-1]["text"] == "資料を外しました：old.pdf"
    assert state.to_json()["resources"] == []
    with pytest.raises(KeyError):
        intake.remove_resource("old.pdf")


def test_too_large_or_badly_named_files_are_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(turn, "MAX_RESOURCE_BYTES", 10)
    intake = runner(tmp_path)
    with pytest.raises(ValueError, match="大きすぎます"):
        intake.add_resource("big.txt", b"x" * 11)
    with pytest.raises(ValueError):
        intake.add_resource(".hidden", b"x")
    assert intake.state().conversation == []


async def test_the_agent_gets_the_list_how_to_read_and_the_rules(tmp_path):
    session = FakeSession()
    intake = runner(tmp_path, session)
    intake.add_resource("guide.pdf", make_pdf(["Exam Guide"]))
    intake.add_resource("book.docx", b"PK\x03\x04\x00\x00")
    await intake.answer({}, "置いたよ")

    prompt, options = session.calls[-1]
    assert "## 置かれた資料" in prompt
    assert "Read で読む場所 extracted/guide.pdf.txt" in prompt
    assert "book.docx（そのほか・読めません" in prompt and "読んだことにしない" in prompt
    assert "Read" in options.allowed_tools
    # 見ていない資料について、記憶や推測で答えない
    assert "記憶や推測で" in options.system_prompt


async def test_no_files_and_no_place_for_them(tmp_path):
    session = FakeSession()
    spec = IntakeSpec(title="要件書", schema=SCHEMA, instructions="要件を聞く")
    intake = IntakeTurnRunner(spec, IntakeStore(tmp_path), dialog=ClaudeDialog(session))
    await intake.answer({}, "テーマ")
    prompt, _ = session.calls[-1]
    assert "## 置かれた資料\n\n（なし。人は画面の「資料」から置けます）" in prompt
    assert intake.state().to_json()["resources"] == []
    with pytest.raises(RuntimeError):
        intake.add_resource("guide.pdf", b"%PDF-")


async def test_the_agent_gets_other_books_requirements_and_can_read_only_their_versions(tmp_path):
    other_dir = tmp_path / "other" / "requirements"
    IntakeStore(other_dir).commit({"audience": "実務半年以上"})
    [version] = IntakeStore(other_dir).versions()
    session = FakeSession()
    spec = IntakeSpec(title="要件書", schema=SCHEMA, instructions="要件を聞く")
    own_dir = tmp_path / "own" / "requirements"
    intake = IntakeTurnRunner(
        spec,
        IntakeStore(own_dir),
        dialog=ClaudeDialog(session),
        other_requirements=[
            turn.OtherRequirements("前の資格本", version.number, version.path, version.committed_at)
        ],
    )
    await intake.answer({}, "前の本と同じ前提で")

    prompt, options = session.calls[-1]
    assert "## ほかの本の確定した要件書" in prompt
    day = version.committed_at[:10]
    assert f"- 前の資格本（バージョン 1、{day} に確定）：Read で読む場所 {version.path}" in prompt
    # 読めるのはバージョンの置き場だけ（ほかの本のフォルダ全体ではない）
    assert options.add_dirs == [str(other_dir / "versions")]
    # 推測で埋めず、項目ごとに人に確かめる
    assert "そのまま使う／この本に合わせて直す" in options.system_prompt


async def test_no_other_books_requirements(tmp_path):
    session = FakeSession()
    intake = runner(tmp_path, session)
    await intake.answer({}, "テーマ")
    prompt, options = session.calls[-1]
    assert "## ほかの本の確定した要件書\n\n（なし）" in prompt
    assert options.add_dirs == []
