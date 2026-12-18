"""ローカルの本を読み、教材の不足と機械検査の差を JSON で標準出力に書く。"""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.checks import machine_check
from evertome.generation.application.feedback import findings, summarize
from evertome.generation.domain.design import MaterialFinding, chapter_ids


def recheck(root: Path, targets: set[str]) -> dict[str, list[str]]:
    """章の検査が書き出すサイト・図・CSS は写しの中だけに残す。"""
    if not targets:
        return {}
    with TemporaryDirectory() as tmp:
        copy = Path(tmp) / "book"
        copy.mkdir()
        for name in (
            "book.json",
            "design",
            "manuscript",
            "assets",
            "figures",
            "code",
            "write/ledger.json",
        ):
            source = root / name
            if source.is_dir():
                shutil.copytree(
                    source,
                    copy / name,
                    ignore=shutil.ignore_patterns(".git", ".venv", "node_modules"),
                )
            elif source.is_file():
                (copy / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, copy / name)
        services = open_book(copy)
        design = services.plan.latest_design()
        known = chapter_ids(design["outline"]) if design else []
        return {
            chapter: machine_check(services, chapter) if chapter in known else ["章がない"]
            for chapter in sorted(targets)
        }


def gap_index(snapshot: dict[str, Any]) -> dict[tuple[str, str], set[str]]:
    index: dict[tuple[str, str], set[str]] = {}
    for gap in snapshot.get("gaps", []):
        for target in gap["targets"]:
            key = (target["book"], target["chapter"])
            index.setdefault(key, set()).add(f"{gap['kind']} / {gap['need']}")
    return index


def report(roots: list[Path], before: dict[str, Any] | None = None) -> dict[str, Any]:
    previous = (before or {}).get("checks", {})
    checks: dict[str, dict[str, list[str]]] = {}
    records = []
    comparison: dict[str, Any] = {}
    for root in roots:
        key = root.name
        if key in checks or not root.is_dir():
            raise ValueError(f"本のIDが重複、またはフォルダがありません：{key}")
        book = open_book(root)
        entries = list(findings(book))
        reviews = sorted(
            (book.paths.design_dir / "reviews").glob("round-*.json"),
            key=lambda path: int(path.stem.split("-")[-1]),
        )
        if reviews:
            review = json.loads(reviews[-1].read_text(encoding="utf-8"))
            for item in review.get("material_findings", []):
                chapter = item.pop("chapter_id")
                entries.append((chapter, MaterialFinding.model_validate(item)))
        records.extend((key, chapter, entry) for chapter, entry in entries)
        old = previous.get(key, {})
        targets = {chapter for chapter, _ in entries}.union(old)
        checks[key] = recheck(root, targets)
        comparison[key] = {
            chapter: dict(
                removed=sorted(set(errors) - set(checks[key][chapter])),
                added=sorted(set(checks[key][chapter]) - set(errors)),
            )
            for chapter, errors in old.items()
        }
    if set(previous) - set(checks):
        raise ValueError("前回の対象の本をすべて指定してください")
    current = summarize(records)
    old_gaps = gap_index(before or {})
    new_gaps = gap_index(current)
    for book_id, chapters in comparison.items():
        for chapter_id, change in chapters.items():
            key = (book_id, chapter_id)
            old_needs = old_gaps.get(key, set())
            new_needs = new_gaps.get(key, set())
            change["no_longer_reported"] = sorted(old_needs - new_needs)
            change["newly_reported"] = sorted(new_needs - old_needs)
    return dict(**current, checks=checks, comparison=comparison)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("books", nargs="+", type=Path)
    parser.add_argument("--before", type=Path)
    args = parser.parse_args()
    before = json.loads(args.before.read_text(encoding="utf-8")) if args.before else None
    print(json.dumps(report(args.books, before), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
