"""クライアントは clients/ の下に置き、サーバー（src/evertome）との境目を縛る（#496、ADR 0093）。

クライアント（画面・アプリ・利用者向けの CLI）は、サーバーのコードを読まず、サーバーのフォルダにも
書き出さない。サーバーとつなぐのは API の約束（api/openapi.json）だけ。
"""

import subprocess
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
CLIENTS = REPOSITORY / "clients"
SERVER_SOURCE = "src/evertome"


def tracked_files(folder: str) -> list[str]:
    return subprocess.run(
        ["git", "ls-files", "--", folder],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()


def test_the_screen_lives_under_clients():
    assert (CLIENTS / "web" / "package.json").is_file()
    assert not (REPOSITORY / "web").exists()


def test_clients_do_not_name_the_server_source():
    """読む（import）のも、書き出す（ビルドの置き場）のも、サーバーのフォルダを名指ししない。"""
    offenders = []
    for name in tracked_files("clients"):
        path = REPOSITORY / name
        if path.suffix not in {".ts", ".tsx", ".js", ".mjs", ".json", ".html", ".css", ".py"}:
            continue
        if name.endswith("package-lock.json"):
            continue
        if SERVER_SOURCE in path.read_text(encoding="utf-8", errors="ignore"):
            offenders.append(name)
    assert offenders == []


def test_the_screen_build_stays_inside_the_client():
    config = (CLIENTS / "web" / "vite.config.ts").read_text(encoding="utf-8")
    assert 'outDir: "dist"' in config


def test_the_screen_build_is_not_tracked():
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", "clients/web/dist/index.html"], cwd=REPOSITORY, check=False
    )
    assert ignored.returncode == 0
