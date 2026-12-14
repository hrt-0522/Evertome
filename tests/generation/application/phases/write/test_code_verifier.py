"""コードの検証役：章のコードをサンドボックスで動かし、終了コードを関門で見る（#68）。"""

from pathlib import Path

from evertome.common.files import read_json, write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.progress import ChapterRounds
from evertome.generation.application.phases.write import nodes
from evertome.generation.application.phases.write.graphs import CHAPTER
from evertome.generation.application.phases.write.roles import make_roles
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.models import PRODUCTION

from .test_write import run_write, simulated_book


def verifying_book(root: Path) -> None:
    simulated_book(root)
    meta = read_json(BookPaths(root).meta_path)
    write_json_atomic(BookPaths(root).meta_path, {**meta, "verify_code": True})


def verifier_role():
    return next(role for role in make_roles(PRODUCTION) if role.name == "code_verifier")


def test_verifier_runs_bash_only_in_a_sandbox_without_outside_services():
    role = verifier_role()
    assert "Bash" in role.allowed_tools
    sandbox = role.sandbox
    assert sandbox["enabled"] and sandbox["failIfUnavailable"]
    assert sandbox["allowUnsandboxedCommands"] is False  # サンドボックスの外に出る逃げ道を閉じる
    domains = sandbox["network"]["allowedDomains"]
    assert "pypi.org" in domains and "registry.npmjs.org" in domains
    assert not any("anthropic" in domain or "amazonaws" in domain for domain in domains)
    assert role.env["PYTHONDONTWRITEBYTECODE"] == "1"  # コードのフォルダに __pycache__ を作らない


def test_verifier_cannot_change_the_chapter(tmp_path):
    from evertome.workflow import NodeContext

    paths = BookPaths(tmp_path)
    context = NodeContext(
        run_id="r",
        graph_name="chapter",
        node_id="code_verifier",
        context={"chapter_id": "ch01", "attempt": 1, "round": 1},
        project_root=tmp_path,
        run_dir=tmp_path / "runs",
        span=None,  # type: ignore[arg-type]
        services=open_book(tmp_path),
    )
    protected = verifier_role().protected_paths(context)
    for path in (paths.manuscript_dir, paths.code_dir, paths.figures_dir, paths.write_dir):
        assert path in protected
    assert paths.verify_dir not in protected


async def test_off_by_default_and_the_gate_does_not_ask_for_runs(book, run_plan):
    simulated_book(book)
    await run_plan(book)
    report = await run_write(book)
    assert report.outcome == "written"
    paths = BookPaths(book)
    assert not any(paths.rounds_dir("ch01").glob("*/verify.json"))


async def test_failed_run_fails_the_gate_and_the_next_round_passes(book, run_plan):
    verifying_book(book)
    await run_plan(book)
    report = await run_write(book)
    assert (report.status, report.outcome) == ("completed", "written")
    paths = BookPaths(book)
    store = ChapterRounds(paths)
    # 作り物の検証役は ch01 の 1 周目で失敗を返す → 関門で落ち、2 周目で通る
    first = store.round_file("ch01", 1, 1, "verify")
    second = store.round_file("ch01", 1, 2, "verify")
    assert first["passed"] is False and second["passed"] is True
    assert (paths.code_dir / "ch01" / "example.py").exists()


def test_gate_checks_every_code_file_and_exit_codes(tmp_path):
    paths = BookPaths(tmp_path)
    code = paths.code_dir / "ch01"
    code.mkdir(parents=True)
    (code / "hello.py").write_text("print(1)\n", encoding="utf-8")
    (code / "client.py").write_text("print(2)\n", encoding="utf-8")
    (code / "settings.json").write_text("{}\n", encoding="utf-8")
    (code / "RUN_LOG.md").write_text("未実行\n", encoding="utf-8")
    assert nodes.code_files(paths, "ch01") == [
        "code/ch01/client.py",
        "code/ch01/hello.py",
        "code/ch01/settings.json",
    ]
    report = {
        "runs": [
            {
                "command": "python code/ch01/hello.py",
                "files": ["code/ch01/hello.py"],
                "exit_code": 0,
                "mocked": "",
                "summary": "1 が出た",
            },
            {
                "command": "python verify/ch01/run_client.py",
                "files": ["code/ch01/client.py"],
                "exit_code": 1,
                "mocked": "httpx の通信",
                "summary": "TypeError: max_tokens がない",
            },
        ],
        "not_executable": [{"file": "code/ch01/settings.json", "reason": "設定の例"}],
        "problems": [],
        "environment": "Python 3.13",
    }
    problems = nodes.verify_problems(report, nodes.code_files(paths, "ch01"))
    assert problems == [
        "コードの検証：python verify/ch01/run_client.py が終了コード 1"
        "（TypeError: max_tokens がない）"
    ]
    report["runs"][1]["exit_code"] = 0
    report["not_executable"] = []
    assert nodes.verify_problems(report, nodes.code_files(paths, "ch01")) == [
        "コードの検証：動かしていないコード：code/ch01/settings.json"
    ]
    assert nodes.verify_problems(None, ["code/ch01/hello.py"]) == ["コードの検証の記録がない"]


def test_graph_has_the_verifier_between_the_reviews_and_the_gate():
    nodes_by_id = {node.id: node for node in CHAPTER.nodes}
    assert nodes_by_id["code_verifier"].role == "code_verifier"
    edges = {(edge.source, edge.on): edge.target for edge in CHAPTER.edges}
    assert edges[("citation_reviewer", "done")] == "plan_verify"
    assert edges[("plan_verify", "verify")] == "code_verifier"
    assert edges[("plan_verify", "skip")] == "gate"
    assert edges[("code_verifier", "done")] == "gate"
    assert edges[("code_verifier", "error")] == "verify_error"
    assert edges[("code_verifier", "violated")] == "mark_invalid"
