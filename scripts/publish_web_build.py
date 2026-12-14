"""ビルドした画面を GitHub の Release `web-builds` に添付する（CI が動かす。#495、ADR 0090）。

ビルドした画面（clients/web/dist）は git に入れない。CI が clients/web をビルドし、
`web-<印>.tar.gz` にまとめて添付する。印は clients/web の git の木のハッシュ
（`git rev-parse HEAD:clients/web`）。
サーバーは起動するときに、同じ印の添付を受け取る（src/evertome/entrypoints/web_build.py）。

- 同じ印の添付がもうあれば、中身が同じかを確かめるだけにする。違えば落とす（ビルドが毎回同じに
  ならない＝印から中身が決まらないので、受け取る側が信じられなくなる）
- 添付は新しいものから KEEP_ASSETS 個だけ残す

使い方：`python3 scripts/publish_web_build.py`（GH_TOKEN と REPOSITORY が要る）
"""

import gzip
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_DIR = ROOT / "clients" / "web" / "dist"  # clients/web で npm run build したもの
SOURCE_ID_FILE = ".source-id"
RELEASE_TAG = "web-builds"
RELEASE_NOTES = (
    "CI がビルドした画面（web-<clients/web/ の木のハッシュ>.tar.gz）。"
    "サーバーが起動するときに受け取る（ADR 0090）。"
)
KEEP_ASSETS = 100


def asset_name(source_id: str) -> str:
    return f"web-{source_id}.tar.gz"


def pack(static_dir: Path) -> bytes:
    """static の中身を根に置いた tar.gz。

    時刻・持ち主・並びをそろえ、同じファイルなら同じバイトにする。
    """
    files = sorted(
        path for path in static_dir.rglob("*") if path.is_file() and path.name != SOURCE_ID_FILE
    )
    tar_buffer = io.BytesIO()
    with tarfile.open(fileobj=tar_buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for path in files:
            data = path.read_bytes()
            info = tarfile.TarInfo(path.relative_to(static_dir).as_posix())
            info.size = len(data)
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(data))
    gzip_buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=gzip_buffer, mode="wb", mtime=0) as compressed:
        compressed.write(tar_buffer.getvalue())
    return gzip_buffer.getvalue()


def contents(archive: bytes) -> dict[str, str]:
    """添付の中身（ファイルの名前 → SHA-256）。"""
    digests: dict[str, str] = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar.getmembers():
            extracted = tar.extractfile(member)
            if extracted is not None:
                digests[member.name] = hashlib.sha256(extracted.read()).hexdigest()
    return digests


def git_source_id() -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD:clients/web"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def gh(*arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["gh", *arguments], capture_output=True, text=True, check=check)


def ensure_release(repository: str) -> None:
    if gh("release", "view", RELEASE_TAG, "--repo", repository, check=False).returncode == 0:
        return
    gh(
        "release", "create", RELEASE_TAG,
        "--repo", repository,
        "--prerelease",
        "--title", "ビルドした画面",
        "--notes", RELEASE_NOTES,
    )  # fmt: skip


def release_assets(repository: str) -> list[dict[str, object]]:
    output = gh("api", f"repos/{repository}/releases/tags/{RELEASE_TAG}").stdout
    return json.loads(output)["assets"]


def download_asset(repository: str, name: str) -> bytes:
    with tempfile.TemporaryDirectory() as work:
        gh(
            "release", "download", RELEASE_TAG,
            "--repo", repository, "--pattern", name, "--dir", work,
        )  # fmt: skip
        return (Path(work) / name).read_bytes()


def prune(repository: str, assets: list[dict[str, object]]) -> None:
    newest_first = sorted(assets, key=lambda asset: str(asset["created_at"]), reverse=True)
    for asset in newest_first[KEEP_ASSETS:]:
        gh("api", "-X", "DELETE", f"repos/{repository}/releases/assets/{asset['id']}")


def main() -> int:
    repository = os.environ["REPOSITORY"]
    if not (BUILD_DIR / "index.html").is_file():
        print(f"::error::{BUILD_DIR} に画面がビルドされていません（clients/web で npm run build）")
        return 1
    source_id = git_source_id()
    name = asset_name(source_id)
    archive = pack(BUILD_DIR)
    ensure_release(repository)
    assets = release_assets(repository)
    if any(asset["name"] == name for asset in assets):
        if contents(download_asset(repository, name)) != contents(archive):
            print(f"::error::{name} はもうあり、今のビルドと中身が違います")
            print("ビルドが毎回同じになっていないので、印から中身が決まりません")
            return 1
        print(f"{name} はもうあり、中身も同じです")
        return 0
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / name
        path.write_bytes(archive)
        gh("release", "upload", RELEASE_TAG, str(path), "--repo", repository)
    print(f"{name} を添付しました")
    prune(repository, release_assets(repository))
    return 0


if __name__ == "__main__":
    sys.exit(main())
