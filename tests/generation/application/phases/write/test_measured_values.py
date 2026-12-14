"""伏せ字のまま章が合格しないようにし、検証役の出力から値を埋める（#91）。"""

from pathlib import Path

import pytest

from evertome.common.files import read_json, write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.book_meta import BookMetaFile
from evertome.generation.application.books import set_verify_domains
from evertome.generation.application.checks import check_placeholders
from evertome.generation.application.phases.write import nodes, prompts
from evertome.generation.application.phases.write.roles import book_domains, make_roles
from evertome.generation.application.prompts import code_rules
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.models import PRODUCTION
from evertome.workflow import NodeContext


def placeholder_problems(text: str) -> list[str]:
    problems: list[str] = []
    check_placeholders(text, "本文", problems)
    return problems


@pytest.mark.parametrize(
    "text",
    [
        "SGD 学習前 検証 x.xxx（log 3 = 1.099） 検証の正解率 0.xxx",
        "| 数え上げ | xx.x | inf |",
        "文字数 x,xxx,xxx  語彙サイズ V x,xxx",
        "残差なし x.xxe-xx",
        "自作 V=2000 xx / gpt2 xx",
        "曲線は未測定",
    ],
)
def test_placeholders_fail_the_check(text):
    problems = placeholder_problems(text)
    assert len(problems) == 1 and "値の伏せ字" in problems[0]


@pytest.mark.parametrize(
    "text",
    [
        "PyTorch: 2.x.x （環境によって変わる）",
        "パッケージは claude-agent-sdk 0.2.189（0.x のバージョン）",
        "表示された https://xxxx.trycloudflare.com を控える",
        "x = torch.randn(4, 3)  # x.shape は (4, 3)",
        "max_tokens と index",
    ],
)
def test_versions_urls_and_code_are_not_placeholders(text):
    assert placeholder_problems(text) == []


def context_for(root: Path, round_number: int = 1) -> NodeContext:
    return NodeContext(
        run_id="r",
        graph_name="chapter",
        node_id="code_verifier",
        context={"chapter_id": "ch01", "attempt": 1, "round": round_number},
        project_root=root,
        run_dir=root / "runs",
        span=None,  # type: ignore[arg-type]
        services=open_book(root),
    )


def role(name: str):
    return next(role for role in make_roles(PRODUCTION) if role.name == name)


def test_gate_needs_the_output_saved_under_verify(tmp_path):
    paths = BookPaths(tmp_path)
    run = {
        "command": "python code/ch01/train.py",
        "files": ["code/ch01/train.py"],
        "exit_code": 0,
        "mocked": "",
        "summary": "損失が下がった",
        "log": "verify/ch01/train.log",
    }
    report = {"runs": [run], "problems": [], "environment": "Python 3.13"}
    files = ["code/ch01/train.py"]
    missing = nodes.verify_problems(report, files, tmp_path)
    assert missing == [
        "コードの検証：python code/ch01/train.py の出力が verify/ の下に保存されていない"
    ]
    (paths.verify_dir / "ch01").mkdir(parents=True)
    (paths.verify_dir / "ch01" / "train.log").write_text("step 0 loss 1.099\n", encoding="utf-8")
    assert nodes.verify_problems(report, files, tmp_path) == []
    # verify/ の外のファイルは出力の記録として認めない
    (paths.code_dir / "ch01").mkdir(parents=True)
    (paths.code_dir / "ch01" / "train.log").write_text("作った値\n", encoding="utf-8")
    run["log"] = "code/ch01/train.log"
    assert nodes.verify_problems(report, files, tmp_path) != []


def test_writer_reads_but_cannot_write_the_verifier_output(tmp_path):
    protected = role("writer").protected_paths(context_for(tmp_path))
    assert BookPaths(tmp_path).verify_dir in protected


def test_writer_gets_the_verify_results_and_the_rules_to_copy_values():
    section = prompts.previous_section(
        {
            "verify": {
                "environment": "Python 3.13・torch 2.9",
                "runs": [
                    {
                        "command": "python ../../code/ch04/ch04_summary.py",
                        "exit_code": 0,
                        "summary": "SGD と AdamW を学習した",
                        "log": "verify/ch04/ch04_summary.log",
                    }
                ],
                "problems": [],
            }
        }
    )
    assert "verify/ch04/ch04_summary.log" in section and "値を作らない" in section
    verified = code_rules("ch04", verified=True)
    assert "verify/ch04/" in verified and "未実行" not in verified
    not_run = code_rules("ch04", verified=False)
    assert "未実行" in not_run and "伏せ字で埋めて場所だけ取らない" in not_run


def test_book_domains_are_added_to_the_sandbox(tmp_path):
    paths = BookPaths(tmp_path)
    write_json_atomic(paths.meta_path, {"name": "本", "verify_domains": ["www.aozora.gr.jp"]})
    verifier = role("code_verifier")
    sandbox = verifier.sandbox_for(context_for(tmp_path))
    domains = sandbox["network"]["allowedDomains"]
    assert "pypi.org" in domains and "www.aozora.gr.jp" in domains
    assert sandbox["allowUnsandboxedCommands"] is False
    # 役の定義そのものは書き換えない（ほかの本に広がらない）
    assert "www.aozora.gr.jp" not in verifier.sandbox["network"]["allowedDomains"]
    assert "www.aozora.gr.jp" in book_domains(context_for(tmp_path))


def test_verifier_waits_for_long_runs():
    assert int(role("code_verifier").env["BASH_MAX_TIMEOUT_MS"]) >= 60 * 60 * 1000


def test_domains_are_checked_before_they_are_saved(tmp_path):
    class Services:
        paths = BookPaths(tmp_path)
        meta = BookMetaFile(paths.meta_path)

    write_json_atomic(Services.paths.meta_path, {"name": "本"})
    saved = set_verify_domains(Services(), ["WWW.Aozora.gr.jp", " ", "www.aozora.gr.jp"])  # type: ignore[arg-type]
    assert saved == ["www.aozora.gr.jp"]
    with pytest.raises(ValueError, match="https://"):
        set_verify_domains(Services(), ["https://www.aozora.gr.jp/cards"])  # type: ignore[arg-type]
    assert read_json(Services.paths.meta_path)["verify_domains"] == ["www.aozora.gr.jp"]


def test_verifier_ignores_timing_jitter_and_relay_cuts():
    """時間の揺れや通信の中継の切断で、章を落とさない（#91。LLM 入門の 7 章で起きた）。"""
    text = prompts.verify_prompt({}, {"outline": {"title": "本"}}, _plan(), [], ("pypi.org",))
    assert "実行のたびに揺れる" in text and "problems に入れない" in text
    assert "前の周のログを上書きしない" in text
    assert "IncompleteRead" in text and "curl" in text
    assert "約" in code_rules("ch04", verified=True)


def _plan():
    from evertome.generation.application.checks import ChapterPlan

    return ChapterPlan({"id": "p1", "title": "部"}, {"id": "ch04", "title": "章"}, {})


def verify_output(log: str) -> dict:
    return {
        "runs": [
            {
                "command": "bash verify/ch01/run.sh train",
                "files": ["code/ch01/train.py"],
                "exit_code": 0,
                "summary": "損失が下がった",
                "log": log,
            }
        ],
        "environment": "Python 3.13",
    }


def test_verifier_must_name_the_saved_output_in_the_report():
    """形の時点で、出力のファイルを書き漏らした報告を受け付けない（#326）。"""
    schema = role("code_verifier").output_schema
    run_schema = schema["$defs"]["VerifyRun"]
    assert "log" in run_schema["required"]
    assert run_schema["properties"]["log"]["minLength"] == 1


def test_missing_output_file_retries_the_verifier_not_the_writer(tmp_path):
    """報告の出力のファイルがなければ検証役のエラーにし、執筆の試行を落とさない（#326）。"""
    handler = role("code_verifier").output_handler
    context = context_for(tmp_path)
    result = handler(context, verify_output(""))
    assert result.outcome == "error"
    result = handler(context, verify_output("verify/ch01/train.log"))
    assert result.outcome == "error" and "verify/ch01/train.log" in result.note
    assert context.services.chapter_rounds.round_file("ch01", 1, 1, "verify") is None
    paths = BookPaths(tmp_path)
    (paths.verify_dir / "ch01").mkdir(parents=True)
    (paths.verify_dir / "ch01" / "train.log").write_text("step 0 loss 1.099\n", encoding="utf-8")
    result = handler(context, verify_output("verify/ch01/train.log"))
    assert result.outcome == "done"
    assert context.services.chapter_rounds.round_file("ch01", 1, 1, "verify")["passed"] is True
