"""ビルドした画面を Release から受け取って入れる（#495、ADR 0090）。

ビルドした画面（entrypoints/api/static）は git に入れない。CI が web/ をビルドし、
GitHub の Release `web-builds` に `web-<印>.tar.gz` として添付する。印は web/ の git の木の
ハッシュ（`git rev-parse HEAD:web`）で、同じソースなら同じビルドになる。

サーバーは起動するときに、入っている画面の印（static/.source-id）とソースの印を比べ、
違えば受け取って入れ直す。受け取れなければ前の画面のまま動く。印のない画面（手元で
npm run build したもの）は上書きしない。
"""

import io
import logging
import shutil
import subprocess
import tarfile
import tempfile
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from evertome.common.environment import setting

logger = logging.getLogger(__name__)

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]  # evertome のフォルダ（src の 1 つ上）
SOURCE_ID_FILE = ".source-id"
RELEASE_TAG = "web-builds"
DEFAULT_GITHUB_REPOSITORY = "hrt-0522/evertome"
GITHUB_REPOSITORY_SETTING = "WEB_BUILD_REPOSITORY"  # EVERTOME_WEB_BUILD_REPOSITORY
DOWNLOAD_TIMEOUT_SECONDS = 60

InstallResult = Literal["installed", "current", "local-build", "unavailable", "broken"]
EnsureResult = InstallResult | Literal["no-source"]
Fetch = Callable[[str], bytes | None]


def web_source_id(repository_root: Path) -> str | None:
    """web/ のソースの印（git の木のハッシュ）。git の外なら None。"""
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD:web"],
            cwd=repository_root,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip() or None


def download_url(source_id: str, github_repository: str) -> str:
    return (
        f"https://github.com/{github_repository}/releases/download/"
        f"{RELEASE_TAG}/web-{source_id}.tar.gz"
    )


def fetch_url(url: str) -> bytes | None:
    """URL の中身。ない（404）・つながらないときは None。"""
    try:
        with urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        if error.code != 404:
            logger.warning("画面のビルドを受け取れませんでした（%s）：%s", error.code, url)
        return None
    except (urllib.error.URLError, TimeoutError) as error:
        logger.warning("画面のビルドを受け取れませんでした（%s）：%s", error, url)
        return None


def installed_source_id(static_dir: Path) -> str | None:
    marker = static_dir / SOURCE_ID_FILE
    return marker.read_text(encoding="utf-8").strip() if marker.exists() else None


def install_web_build(
    static_dir: Path, source_id: str, fetch: Fetch, github_repository: str
) -> InstallResult:
    """印 source_id の画面を static_dir に入れる。入れ替えは丸ごと（古いファイルを残さない）。"""
    installed = installed_source_id(static_dir)
    if installed is None and (static_dir / "index.html").exists():
        return "local-build"
    if installed == source_id:
        return "current"
    archive = fetch(download_url(source_id, github_repository))
    if archive is None:
        return "unavailable"
    static_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=static_dir.parent, prefix=".web-build-") as work:
        unpacked = Path(work) / "static"
        try:
            with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
                # data：フォルダの外・リンク・特別なファイルを断る（PEP 706）
                tar.extractall(unpacked, filter="data")
        except (tarfile.TarError, OSError) as error:
            logger.warning("画面のビルドを開けませんでした：%s", error)
            return "broken"
        if not (unpacked / "index.html").is_file():
            logger.warning("画面のビルドに index.html がありません")
            return "broken"
        (unpacked / SOURCE_ID_FILE).write_text(source_id, encoding="utf-8")
        if static_dir.exists():
            shutil.move(static_dir, Path(work) / "previous")
        shutil.move(unpacked, static_dir)
    return "installed"


def ensure_web_build(
    static_dir: Path | None = None,
    repository_root: Path = REPOSITORY_ROOT,
    fetch: Fetch = fetch_url,
) -> EnsureResult:
    """ソースに合う画面を入れる。サーバーの起動と `evertome web install` が呼ぶ。"""
    if static_dir is None:
        # 画面を配るのは API のアプリ。ループのコマンドで FastAPI を読み込まないよう、ここで読む
        from evertome.entrypoints.api.app import STATIC_DIR

        static_dir = STATIC_DIR
    source_id = web_source_id(repository_root)
    if source_id is None:
        return "no-source"
    github_repository = setting(GITHUB_REPOSITORY_SETTING) or DEFAULT_GITHUB_REPOSITORY
    result = install_web_build(static_dir, source_id, fetch, github_repository)
    if result == "unavailable":
        logger.warning(
            "画面のビルド web-%s.tar.gz がまだ Release にありません。前の画面のまま動きます",
            source_id,
        )
    return result
