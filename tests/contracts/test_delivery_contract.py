"""約束 5（公開できる本のバージョン）の契約テスト。生成が作るものを、配布が読めることを守る。"""

import io
import json
import tarfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from textbook_creator.contracts.delivery import (
    MANIFEST_NAME,
    RELEASE_SCHEMA_VERSION,
    ReleaseBook,
    ReleaseError,
    ReleaseFile,
    ReleaseManifest,
    ReleaseMetadata,
    build_release,
    extract_release,
    read_release,
)

BOOK = ReleaseBook(id="llm-intro", slug="llm-intro", title="LLM 入門", git_version="a5caa41")
METADATA = ReleaseMetadata(description="入門の本", audience="開発者", goals=("仕組みが分かる",))
BUILT_AT = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


def make_site(root: Path, index: str = "<h1>目次</h1>") -> Path:
    site = root / "site"
    (site / "chapters").mkdir(parents=True)
    (site / "index.html").write_text(index, encoding="utf-8")
    (site / "chapters" / "01.html").write_text("<p>1 章</p>", encoding="utf-8")
    (site / "style.css").write_bytes(b"body{}")
    return site


def build(site: Path, destination: Path, **changes) -> ReleaseManifest:
    arguments = {
        "book": BOOK,
        "metadata": METADATA,
        "service_version": "0.4.0",
        "built_at": BUILT_AT,
    } | changes
    return build_release(site, destination, **arguments)


def test_build_and_read_round_trip(tmp_path: Path) -> None:
    site = make_site(tmp_path)
    manifest = build(site, tmp_path / "out" / "release.tar")

    assert manifest.schema_version == RELEASE_SCHEMA_VERSION
    assert [item.path for item in manifest.files] == [
        "chapters/01.html",
        "index.html",
        "style.css",
    ]
    assert read_release(tmp_path / "out" / "release.tar") == manifest

    target = tmp_path / "extracted"
    extract_release(tmp_path / "out" / "release.tar", target)
    assert (target / "chapters" / "01.html").read_text(encoding="utf-8") == "<p>1 章</p>"
    assert (target / "style.css").read_bytes() == b"body{}"


def test_same_content_gives_same_release_and_same_bytes(tmp_path: Path) -> None:
    site = make_site(tmp_path)
    first = build(site, tmp_path / "a.tar")
    # 作った時刻と道具のバージョンは指紋に入れない（同じ中身は同じリリース）
    second = build(
        site,
        tmp_path / "b.tar",
        built_at=datetime(2027, 1, 1, tzinfo=UTC),
        service_version="0.5.0",
    )
    assert first.release_id == second.release_id
    build(site, tmp_path / "c.tar")
    assert (tmp_path / "a.tar").read_bytes() == (tmp_path / "c.tar").read_bytes()


@pytest.mark.parametrize(
    "change",
    [
        {"book": BOOK.model_copy(update={"git_version": "b6d7e88"})},
        {"book": BOOK.model_copy(update={"slug": "llm-intro-2"})},
        {"metadata": METADATA.model_copy(update={"audience": "学生"})},
    ],
)
def test_release_id_changes_with_what_is_delivered(tmp_path: Path, change: dict) -> None:
    site = make_site(tmp_path)
    assert (
        build(site, tmp_path / "a.tar").release_id
        != build(site, tmp_path / "b.tar", **change).release_id
    )


def test_one_byte_changes_release_id(tmp_path: Path) -> None:
    first = build(make_site(tmp_path / "one"), tmp_path / "a.tar")
    second = build(make_site(tmp_path / "two", index="<h1>目次!</h1>"), tmp_path / "b.tar")
    assert first.release_id != second.release_id


def rewrite_member(package: Path, name: str, data: bytes) -> None:
    """パッケージの 1 つの中身を書き換えた tar を作り直す（壊れたパッケージを作るため）。"""
    with tarfile.open(package, "r") as archive:
        members = [
            (member, archive.extractfile(member).read())  # type: ignore[union-attr]
            for member in archive.getmembers()
        ]
    with tarfile.open(package, "w") as archive:
        for member, content in members:
            content = data if member.name == name else content
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))


def test_tampered_file_is_rejected(tmp_path: Path) -> None:
    package = tmp_path / "release.tar"
    build(make_site(tmp_path), package)
    rewrite_member(package, "site/index.html", b"<h1>change</h1>")
    with pytest.raises(ReleaseError, match="指紋"):
        read_release(package)


def test_tampered_release_id_is_rejected(tmp_path: Path) -> None:
    package = tmp_path / "release.tar"
    manifest = build(make_site(tmp_path), package)
    raw = manifest.model_dump(mode="json") | {"release_id": "0" * 64}
    rewrite_member(package, MANIFEST_NAME, json.dumps(raw).encode())
    with pytest.raises(ReleaseError, match="release_id"):
        read_release(package)


def test_unknown_schema_version_is_not_read(tmp_path: Path) -> None:
    package = tmp_path / "release.tar"
    manifest = build(make_site(tmp_path), package)
    raw = manifest.model_dump(mode="json") | {"schema_version": "2"}
    rewrite_member(package, MANIFEST_NAME, json.dumps(raw).encode())
    with pytest.raises(ReleaseError, match="知らない約束のバージョン"):
        read_release(package)


def test_unknown_field_is_rejected(tmp_path: Path) -> None:
    package = tmp_path / "release.tar"
    manifest = build(make_site(tmp_path), package)
    raw = manifest.model_dump(mode="json") | {"extra": 1}
    rewrite_member(package, MANIFEST_NAME, json.dumps(raw).encode())
    with pytest.raises(ReleaseError, match="形が約束と合いません"):
        read_release(package)


@pytest.mark.parametrize("path", ["../outside.html", "/etc/passwd", "a\\..\\b"])
def test_paths_outside_the_site_are_rejected(path: str) -> None:
    with pytest.raises(ValueError, match="サイトの外"):
        ReleaseFile(path=path, sha256="0" * 64, size=0)


def test_empty_site_is_rejected(tmp_path: Path) -> None:
    (tmp_path / "site").mkdir()
    with pytest.raises(ReleaseError, match="ファイルがありません"):
        build(tmp_path / "site", tmp_path / "release.tar")


def test_extract_refuses_non_empty_target(tmp_path: Path) -> None:
    package = tmp_path / "release.tar"
    build(make_site(tmp_path), package)
    target = tmp_path / "target"
    target.mkdir()
    (target / "old.html").write_text("old", encoding="utf-8")
    with pytest.raises(ReleaseError, match="空ではありません"):
        extract_release(package, target)


def test_slug_rule_matches_generation() -> None:
    """約束に写した公開用の名前の規則が、生成の規則と同じであること。"""
    from textbook_creator.contracts import delivery
    from textbook_creator.domain import publishing

    assert delivery.SLUG_PATTERN == publishing.SLUG_PATTERN.pattern
