"""要件書のバージョンの Python を探し、掲載コードをそのバージョンで動かす（ADR 0131）。

この計算機に入っているものだけを使い、新しく取りに行かない。構文と名前の制限（lab_policy）を通った
コードだけを、空の環境変数・使い捨てのフォルダ・時間の上限つきの別のプロセスで動かす。
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HOST = Path(__file__).with_name("lesson_host.py")
TIMEOUT = 30
# 常駐のプロセスの PATH は短いので、よく使う置き場も見る
PLACES = ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", str(Path.home() / ".local/bin")]
# macOS では、OS の側でも通信と書き込みを止める
PROFILE = "(version 1)(allow default)(deny network*)(deny file-write*)"


def found_version(python: str) -> str:
    try:
        return subprocess.run(
            [python, "-I", "-S", "-c", "import platform; print(platform.python_version())"],
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def matches(wanted: str, actual: str) -> bool:
    return actual == wanted or actual.startswith(wanted + ".")


def candidates(wanted: str) -> list[str]:
    minor = ".".join(wanted.split(".")[:2])
    search = os.pathsep.join([os.environ.get("PATH", ""), *PLACES])
    names = [f"python{minor}", "python3"]
    found = [path for name in names if (path := shutil.which(name, path=search))]
    found += [f"/Library/Frameworks/Python.framework/Versions/{minor}/bin/python3", sys.executable]
    if uv := shutil.which("uv", path=search):
        listed = subprocess.run(
            [uv, "python", "find", "--no-python-downloads", "--no-project", "--system", wanted],
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            check=False,
        )
        found += listed.stdout.split("\n")[:1]
    return [path for path in found if path]


def interpreter(wanted: str) -> tuple[str, str] | None:
    """求めるバージョンの Python の場所と、実際のバージョン。入っていなければ None。"""
    for path in dict.fromkeys(candidates(wanted)):
        if matches(wanted, actual := found_version(path)):
            return path, actual
    return None


def run_one(python: str, policy: str, example: dict[str, Any]) -> dict[str, str]:
    command = [python, "-I", "-S", "-B", "-X", "utf8", str(HOST)]
    if sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").exists():
        command = ["/usr/bin/sandbox-exec", "-p", PROFILE, *command]
    job = json.dumps(dict(policy=policy, source=example["source"], mock=example.get("mock", "")))
    with tempfile.TemporaryDirectory() as folder:
        try:
            done = subprocess.run(
                command,
                input=job,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=TIMEOUT,
                cwd=folder,
                env={},
                check=True,
            )
            result = json.loads(done.stdout)
            return dict(stdout=result["stdout"], error=result["error"])
        except subprocess.TimeoutExpired:
            return dict(stdout="", error=f"{TIMEOUT} 秒以内に終わらない")
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            return dict(stdout="", error=f"動かす台が止まった {str(error)[-200:]}")


def run_versions(
    versions: list[str], policy: str, examples: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """バージョンごとの結果。actual が空なら、その Python がこの計算機に入っていない。"""
    records: list[dict[str, Any]] = []
    for wanted in versions:
        found = interpreter(wanted)
        records.append(
            dict(
                wanted=wanted,
                actual=found[1] if found else "",
                runs=[
                    dict(file=example["file"], **run_one(found[0], policy, example))
                    for example in examples
                ]
                if found
                else [],
            )
        )
    return records
