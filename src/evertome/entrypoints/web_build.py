"""配る画面を決め、ビルドした画面を Release から受け取って入れる（#495・#496、ADR 0090・0091）。

画面（clients/web）はクライアントで、ビルドしたものは自分のフォルダの dist に置き、サーバーの
フォルダには書き出さない。ビルドしたものは git に入れない。CI がビルドし、GitHub の Release
`web-builds` に `web-<印>.tar.gz` として添付する。印は clients/web の git の木のハッシュ
（`git rev-parse HEAD:clients/web`）で、同じソースなら同じビルドになる。

サーバーが配るのは、手元でビルドした画面（clients/web/dist）があればそれ、なければ Release から
受け取ってサーバーの置き場（entrypoints/api/static）に入れたもの。起動するときに、入っている画面の
印（static/.source-id）とソースの印を比べ、違えば受け取って入れ直す。受け取れなければ前の画面の
まま動く。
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
# 手元でビルドした画面（clients/web で npm run build）
LOCAL_BUILD_DIR = REPOSITORY_ROOT / "clients" / "web" / "dist"
# Release から受け取った画面の置き場（git に入れない。wheel には入れる）
INSTALLED_DIR = Path(__file__).resolve().parent / "api" / "static"
SOURCE_ID_FILE = ".source-id"
RELEASE_TAG = "web-builds"
DEFAULT_GITHUB_REPOSITORY = "hrt-0522/evertome"
GITHUB_REPOSITORY_SETTING = "WEB_BUILD_REPOSITORY"  # EVERTOME_WEB_BUILD_REPOSITORY
DOWNLOAD_TIMEOUT_SECONDS = 60

InstallResult = Literal["installed", "current", "unavailable", "broken"]
EnsureResult = InstallResult | Literal["local-build", "no-source"]
Fetch = Callable[[str], bytes | None]


def screen_dir(local_build: Path = LOCAL_BUILD_DIR, installed: Path = INSTALLED_DIR) -> Path:
    """サーバーが配る画面のフォルダ。手元でビルドしたものがあれば、それを先に使う。"""
    return local_build if (local_build / "index.html").is_file() else installed


def web_source_id(repository_root: Path) -> str | None:
    """clients/web/ のソースの印（git の木のハッシュ）。git の外なら None。"""
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD:clients/web"],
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
    if installed_source_id(static_dir) == source_id:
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
    static_dir: Path = INSTALLED_DIR,
    repository_root: Path = REPOSITORY_ROOT,
    fetch: Fetch = fetch_url,
    local_build: Path = LOCAL_BUILD_DIR,
) -> EnsureResult:
    """ソースに合う画面を入れる。サーバーの起動と `evertome web install` が呼ぶ。

    手元でビルドした画面があれば、それを配るので受け取らない。
    """
    if (local_build / "index.html").is_file():
        return "local-build"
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
