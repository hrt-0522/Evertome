"""約束 5：公開できる本のバージョン（リリース）。

生成が作り、配布が受け取る（docs/design/delivery.md）。

リリースは、サイトのファイル一式と説明書き（manifest.json）を 1 つの tar にまとめたもの。
- 名前（release_id）は、届ける中身の指紋。同じ中身なら同じ名前、1 バイトでも違えば別の名前
- 一度作ったものは書き換えない。読む側は、読むたびに指紋を確かめる
- 説明書きにはこの約束のバージョン（schema_version）を付ける。知らないバージョンは読まない

本のサイトの決まり（Reading Room が並べて配るため。ADR 0066）：
- 中身は Reading Room の `<公開用の名前>/` の下に置かれる。その下だけで完結させる
  （ほかの本やサイトの根を指す道を使わない）
- 外のサイトを読み込まない。埋め込みのスクリプトや装飾を使わない（サイト全体の CSP は 'self' だけ）
- サイトの根のファイル（/favicon.ico・/robots.txt・/_headers など）は Reading Room が出す。
  本は持たない

Reading Room は textbook-creator を import しないので、説明書きの形は JSON Schema
（release_manifest_json_schema。リポジトリの contracts/ に書き出す）で渡す。

指紋に入れるもの：ファイル（道と中身の指紋）・本・紹介の項目。作った時刻と道具のバージョンは
入れない（同じ中身を作り直しても、同じリリースとして扱うため）。
"""

import hashlib
import io
import json
import tarfile
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

RELEASE_SCHEMA_VERSION = "1"
MANIFEST_NAME = "manifest.json"
SITE_PREFIX = "site/"

SHA256_PATTERN = r"^[0-9a-f]{64}$"
# 公開用の名前の規則（domain/publishing.py の SLUG_PATTERN と同じ。
# 約束は生成を import しないので写す。同じことはテストが確かめる）
SLUG_PATTERN = r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$"


class ReleaseError(Exception):
    """リリースのパッケージが約束に合わない（形が違う・指紋が合わない・知らないバージョン）。"""


class ContractModel(BaseModel):
    """約束の型の土台。書き換えず、知らない項目は受け付けない。"""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ReleaseBook(ContractModel):
    """どの本の、どのバージョンから作ったか（約束 1 の textbook.book.*）。"""

    id: str = Field(min_length=1)
    slug: str = Field(pattern=SLUG_PATTERN)
    title: str = Field(min_length=1)
    git_version: str = Field(pattern=r"^[0-9a-f]{7,64}$")


class ReleaseMetadata(ContractModel):
    """本の紹介に使う項目（トップのページの説明）。"""

    description: str = ""
    audience: str = ""
    goals: tuple[str, ...] = ()


class ReleaseFile(ContractModel):
    """サイトの 1 ファイル。path はサイトの根からの道（/ 区切り）。"""

    path: str = Field(min_length=1)
    sha256: str = Field(pattern=SHA256_PATTERN)
    size: int = Field(ge=0)

    @field_validator("path")
    @classmethod
    def stays_inside(cls, path: str) -> str:
        """サイトの根の外を指す道（絶対の道・..・\\）を受け付けない。"""
        relative = PurePosixPath(path)
        if relative.is_absolute() or ".." in relative.parts or "\\" in path:
            raise ValueError(f"サイトの外を指す道です：{path}")
        return path


class ReleaseManifest(ContractModel):
    """リリースの説明書き。"""

    schema_version: Literal["1"] = RELEASE_SCHEMA_VERSION
    release_id: str = Field(pattern=SHA256_PATTERN)
    book: ReleaseBook
    service_version: str = Field(min_length=1)  # 組み立てた道具のバージョン（約束 1）
    built_at: datetime
    metadata: ReleaseMetadata = ReleaseMetadata()
    files: tuple[ReleaseFile, ...] = Field(min_length=1)


def release_manifest_json_schema() -> dict[str, Any]:
    """説明書きの JSON Schema（Draft 2020-12）。Reading Room はこの写しで説明書きを確かめる。"""
    schema = ReleaseManifest.model_json_schema(mode="validation")
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"https://github.com/hrt-0522/textbook-creator/contracts/release-manifest.v{RELEASE_SCHEMA_VERSION}.schema.json",
        **schema,
        "description": "約束 5：公開できる本のバージョン（リリース）の説明書き manifest.json",
    }


def release_id_of(
    book: ReleaseBook, metadata: ReleaseMetadata, files: tuple[ReleaseFile, ...]
) -> str:
    """届ける中身の指紋。ファイルは道の順に並べてから数える。"""
    content = {
        "book": book.model_dump(mode="json"),
        "metadata": metadata.model_dump(mode="json"),
        "files": [item.model_dump(mode="json") for item in sorted(files, key=lambda f: f.path)],
    }
    canonical = json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_release(
    site_dir: Path,
    destination: Path,
    *,
    book: ReleaseBook,
    metadata: ReleaseMetadata,
    service_version: str,
    built_at: datetime,
) -> ReleaseManifest:
    """site_dir の中身をリリースのパッケージ（tar）にして destination に書き、説明書きを返す。

    同じ中身なら、同じ release_id で、バイトまで同じ tar になる（時刻・持ち主を固定する）。
    """
    paths = sorted(
        (path for path in site_dir.rglob("*") if path.is_file()),
        key=lambda path: path.relative_to(site_dir).as_posix(),
    )
    if not paths:
        raise ReleaseError(f"サイトにファイルがありません：{site_dir}")
    files = tuple(
        ReleaseFile(
            path=path.relative_to(site_dir).as_posix(),
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            size=path.stat().st_size,
        )
        for path in paths
    )
    manifest = ReleaseManifest(
        release_id=release_id_of(book, metadata, files),
        book=book,
        service_version=service_version,
        built_at=built_at,
        metadata=metadata,
        files=files,
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(destination, "w", format=tarfile.PAX_FORMAT) as archive:
        add_bytes(archive, MANIFEST_NAME, manifest_bytes(manifest))
        for path, item in zip(paths, files, strict=True):
            add_bytes(archive, SITE_PREFIX + item.path, path.read_bytes())
    return manifest


def read_release(package: Path) -> ReleaseManifest:
    """パッケージの説明書きを読み、中身の指紋をすべて確かめる。合わなければ ReleaseError。"""
    with tarfile.open(package, "r") as archive:
        manifest = parse_manifest(read_member(archive, MANIFEST_NAME))
        site_members = {
            member.name.removeprefix(SITE_PREFIX): member
            for member in archive.getmembers()
            if member.name.startswith(SITE_PREFIX)
        }
        if set(site_members) != {item.path for item in manifest.files}:
            raise ReleaseError("パッケージのファイルが、説明書きの一覧と合いません")
        for item in manifest.files:
            data = read_member(archive, SITE_PREFIX + item.path)
            if len(data) != item.size or hashlib.sha256(data).hexdigest() != item.sha256:
                raise ReleaseError(f"ファイルの指紋が合いません：{item.path}")
    if release_id_of(manifest.book, manifest.metadata, manifest.files) != manifest.release_id:
        raise ReleaseError("release_id が中身の指紋と合いません")
    return manifest


def extract_release(package: Path, target: Path) -> ReleaseManifest:
    """指紋を確かめてから、サイトのファイルを target に取り出す（target は空か、ないこと）。"""
    manifest = read_release(package)
    if target.exists() and any(target.iterdir()):
        raise ReleaseError(f"取り出す先が空ではありません：{target}")
    with tarfile.open(package, "r") as archive:
        for item in manifest.files:
            destination = target / safe_relative_path(item.path)
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(read_member(archive, SITE_PREFIX + item.path))
    return manifest


# ---- 内側の部品 --------------------------------------------------------------------


def manifest_bytes(manifest: ReleaseManifest) -> bytes:
    text = json.dumps(manifest.model_dump(mode="json"), ensure_ascii=False, indent=2)
    return (text + "\n").encode("utf-8")


def parse_manifest(data: bytes) -> ReleaseManifest:
    try:
        raw = json.loads(data)
    except json.JSONDecodeError as error:
        raise ReleaseError(f"説明書きが JSON ではありません：{error}") from error
    version = raw.get("schema_version") if isinstance(raw, dict) else None
    if version != RELEASE_SCHEMA_VERSION:
        raise ReleaseError(f"知らない約束のバージョンです：{version!r}")
    try:
        return ReleaseManifest.model_validate(raw)
    except ValidationError as error:
        raise ReleaseError(f"説明書きの形が約束と合いません：{error}") from error


def add_bytes(archive: tarfile.TarFile, name: str, data: bytes) -> None:
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mtime = 0
    info.mode = 0o644
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    archive.addfile(info, io.BytesIO(data))


def read_member(archive: tarfile.TarFile, name: str) -> bytes:
    try:
        member = archive.getmember(name)
    except KeyError as error:
        raise ReleaseError(f"パッケージに {name} がありません") from error
    if not member.isfile():
        raise ReleaseError(f"{name} がふつうのファイルではありません")
    handle = archive.extractfile(member)
    if handle is None:
        raise ReleaseError(f"{name} を読めません")
    return handle.read()


def safe_relative_path(path: str) -> PurePosixPath:
    """取り出す先の外に出る道（絶対の道・..）を受け付けない。"""
    relative = PurePosixPath(path)
    if relative.is_absolute() or ".." in relative.parts:
        raise ReleaseError(f"取り出せない道です：{path}")
    return relative
