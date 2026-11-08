"""常駐して動かすための部品（続きから動かす判断と、macOS の launchd の設定）。

daemon コマンドは、入口のグラフのいちばん新しい実行を見て、次のどれかをする。
- 終わっていない（running・waiting・paused・stopped）→ 続きから動かす
- 実行がまだない → 新しく始める
- 終わった（completed）・失敗した（failed）→ 何もしない（失敗は通知する）

プロセスが落ちたら launchd が起こし直し、この判断でまた続きから動く。
あなたが止めた（STOP ファイル）ときは、正常に終わるので起こし直されない。
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal
from xml.sax.saxutils import escape

RESUMABLE = ("running", "waiting", "paused", "stopped")


@dataclass(frozen=True)
class DaemonAction:
    kind: Literal["resume", "start", "done", "failed"]
    run_id: str | None = None


def decide_daemon_action(runs: list[dict[str, Any]], graph: str) -> DaemonAction:
    """runs は新しい順（RunReader.list_runs の形）。"""
    for run in runs:
        if run.get("graph") != graph:
            continue
        status = run.get("status")
        if status in RESUMABLE:
            return DaemonAction("resume", run["run_id"])
        if status == "failed":
            return DaemonAction("failed", run["run_id"])
        return DaemonAction("done", run["run_id"])
    return DaemonAction("start")


def render_launchd_plist(
    label: str,
    arguments: list[str],
    working_directory: Path,
    log_directory: Path,
    path_env: str,
    keep_alive_always: bool = False,
) -> str:
    # keep_alive_always：いつでも起こし直す（画面のサーバー）。
    # そうでなければ、落ちたときだけ起こし直す
    keep_alive = (
        "  <true/>"
        if keep_alive_always
        else "  <dict>\n    <key>SuccessfulExit</key>\n    <false/>\n  </dict>"
    )
    argument_lines = "\n".join(f"    <string>{escape(argument)}</string>" for argument in arguments)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>{escape(label)}</string>
  <key>ProgramArguments</key>
  <array>
{argument_lines}
  </array>
  <key>WorkingDirectory</key>
  <string>{escape(str(working_directory))}</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key>
    <string>{escape(path_env)}</string>
  </dict>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
{keep_alive}
  <key>ThrottleInterval</key>
  <integer>60</integer>
  <key>StandardOutPath</key>
  <string>{escape(str(log_directory / "server.out"))}</string>
  <key>StandardErrorPath</key>
  <string>{escape(str(log_directory / "server.err"))}</string>
</dict>
</plist>
"""


def current_path_env() -> str:
    return os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
