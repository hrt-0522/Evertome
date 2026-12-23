"""pytest のトレース初期化が届かない、新しい Python プロセスで起動する。"""

import json
import os
import subprocess
import sys

from book_fixtures import REQUIREMENTS

# 実際の -m と同じ入口を使い、ログインとモデル、描画ツールだけを代役にする。
SETUP = """
from types import SimpleNamespace
from evertome.entrypoints import bootstrap
from evertome.generation.adapters.claude.login import AppLogin
from evertome.generation.adapters.fake.rendering import SimulatedRenderer
from evertome.generation.adapters.rendering import browser

def forbidden(*args, **kwargs):
    raise AssertionError("SDK 禁止")
AppLogin.agent_environment = forbidden
AppLogin.status = lambda self: SimpleNamespace(configured=True)
make_runner = bootstrap.make_runner
bootstrap.make_runner = lambda app, simulate: make_runner(app, simulate=True, simulate_step=0)
bootstrap.BrowserRenderer = browser.BrowserRenderer = lambda **kwargs: SimulatedRenderer()
"""


def test_standalone_new_traces_all_phases_and_rejects_substitutes(tmp_path):
    (tmp_path / "sitecustomize.py").write_text(SETUP)
    requirements = tmp_path / "requirements.json"
    requirements.write_text(json.dumps(REQUIREMENTS))
    target = tmp_path / "fresh"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "evertome.entrypoints.verify_learning",
            "--new",
            str(target),
            "--requirements",
            str(requirements),
        ],
        cwd=tmp_path,
        env={
            "PATH": os.environ["PATH"],
            "PYTHONPATH": str(tmp_path),
            "HOME": str(tmp_path),
            "EVERTOME_APP_DATA_DIR": str(tmp_path / "app"),
            "GIT_CONFIG_NOSYSTEM": "1",
        },
        capture_output=True,
        text=True,
        timeout=90,
    )
    if not result.stdout.startswith("{"):
        raise AssertionError("検証コマンドが監査前に停止した")
    report = json.loads(result.stdout)
    assert result.returncode == 1 and not report["passed"]
    assert any("代役" in p for p in report["problems"])
    assert {a["source"] for a in report["calls"]} == {"substitute"}
    assert {a["role"] for a in report["calls"]} >= {
        "planner_detail",
        "writer",
        "cross_reviewer",
        "fixer",
    }
    assert len(list(target.glob("*/runs/*/spans.jsonl"))) == 4
    assert report["planning"] and not report["planning"][-1]["errors"]
    assert report["chapters"] and all(c["status"] == "passed" for c in report["chapters"].values())
    assert not any(
        "仕上げまたは全体査読が不完全" in p or "未解決の修正" in p for p in report["problems"]
    )
