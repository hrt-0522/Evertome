"""macOS の launchd の設定（常駐させる plist を書き出す）。

プロセスが落ちたら launchd が起こし直し、application/loops.py の判断でまた続きから動く。
あなたが止めた（STOP ファイル）ときは、正常に終わるので起こし直されない。
"""

import os
from pathlib import Path
from typing import Literal
from xml.sax.saxutils import escape

# macOS がディスクと CPU をどれだけ絞るか
ProcessType = Literal["Background", "Standard", "Adaptive", "Interactive"]


def render_launchd_plist(
    label: str,
    arguments: list[str],
    working_directory: Path,
    log_directory: Path,
    log_name: str,
    path_env: str,
    keep_alive_always: bool = False,
    process_type: ProcessType = "Standard",
) -> str:
    # log_name：ログのファイル名（log_name.out と log_name.err）。常駐させるものごとに使う側が決める
    # keep_alive_always：いつでも起こし直す（画面のサーバー）。
    # そうでなければ、落ちたときだけ起こし直す
    # process_type：macOS がディスクと CPU をどれだけ絞るか。画面のサーバーは人が待つので
    # Interactive にする（絞られると本の一覧に 10 秒かかった。#294）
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
  <key>ProcessType</key>
  <string>{process_type}</string>
  <key>ThrottleInterval</key>
  <integer>60</integer>
  <key>StandardOutPath</key>
  <string>{escape(str(log_directory / f"{log_name}.out"))}</string>
  <key>StandardErrorPath</key>
  <string>{escape(str(log_directory / f"{log_name}.err"))}</string>
</dict>
</plist>
"""


def current_path_env() -> str:
    return os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")
