"""テストで使う、配布用のサイト Reading Room の作り物（#416）。

Reading Room は別のリポジトリ（hrt-0522/reading-room）の道具なので、TC のテストでは動かさない。
- make_reading_room：Reading Room の手元の写し（望む状態の environments/*.json だけ）と、その origin
- simulate_reading_room_deploy：reading-room deploy の作り物。望む状態に書いたリリースを
  取り出して公開用リポジトリのブランチに置き、本物と同じ形の 1 行の JSON を返す。git は本物を動かす
"""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from textbook_creator.contracts.delivery import extract_release
from textbook_creator.delivery.adapters.reading_room import run_command


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


def make_reading_room(root: Path) -> tuple[Path, Path]:
    """Reading Room の手元の写しと、その origin（bare）。望む状態は空で始める。"""
    origin = root / "reading-room.git"
    git("init", "--bare", "--initial-branch=main", str(origin), cwd=root)
    clone = root / "reading-room"
    git("clone", "--quiet", str(origin), str(clone), cwd=root)
    (clone / "environments").mkdir()
    for name in ("staging", "production"):
        (clone / "environments" / f"{name}.json").write_text(
            '{\n  "schema_version": "1",\n  "books": {}\n}\n', encoding="utf-8"
        )
    git("add", "--all", cwd=clone)
    git("commit", "--quiet", "-m", "始める", cwd=clone)
    git("push", "--quiet", "origin", "HEAD:main", cwd=clone)
    return clone, origin


def simulate_reading_room_deploy(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    """reading-room deploy の作り物（uv 以外のコマンドは本物を動かす）。"""
    if command[0] != "uv":
        return run_command(command, cwd)

    def option(name: str) -> str:
        return command[command.index(name) + 1]

    books = json.loads(Path(option("--environment")).read_text(encoding="utf-8"))["books"]
    releases = Path(option("--releases"))
    branch = option("--branch")
    with tempfile.TemporaryDirectory() as temporary:
        checkout = Path(temporary) / "site"
        cloned = run_command(["git", "clone", "--quiet", option("--site-repo"), str(checkout)], cwd)
        if cloned.returncode != 0:
            return subprocess.CompletedProcess(
                command, 1, "", f"出せませんでした：git clone が失敗しました：{cloned.stderr}"
            )
        heads = git("ls-remote", "--heads", "origin", cwd=checkout)
        start = next((name for name in (branch, "main") if f"refs/heads/{name}" in heads), None)
        if start:
            git("checkout", "--quiet", "-B", branch, f"origin/{start}", cwd=checkout)
        else:
            git("checkout", "--quiet", "--orphan", branch, cwd=checkout)
        for entry in checkout.iterdir():
            if entry.name != ".git":
                shutil.rmtree(entry) if entry.is_dir() else entry.unlink()
        for slug, entry in books.items():
            extract_release(releases / f"{entry['release_id']}.tar", checkout / slug)
        (checkout / "index.html").write_text("Reading Room", encoding="utf-8")
        git("add", "--all", cwd=checkout)
        changed = bool(git("status", "--porcelain", cwd=checkout).strip())
        if changed:
            git("commit", "--quiet", "-m", "出す", cwd=checkout)
            git("push", "--quiet", "origin", f"HEAD:refs/heads/{branch}", cwd=checkout)
        commit = git("rev-parse", "HEAD", cwd=checkout).strip()
    answer = {"branch": branch, "changed": changed, "commit": commit}
    return subprocess.CompletedProcess(command, 0, json.dumps(answer) + "\n", "")
