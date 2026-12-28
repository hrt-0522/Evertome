"""計画フェーズのファイルの読み書き。"""

import json
from pathlib import Path
from typing import Any

from evertome.common.files import now_iso, read_json, write_json_atomic
from evertome.generation.adapters.storage.book_files import BookFileStore
from evertome.generation.domain.design import Outline, PartDetail
from evertome.generation.domain.layout import BookPaths


def issue_line(issue: dict[str, Any]) -> str:
    where = f"[{issue.get('target')}] {issue.get('location')}"
    if issue.get("status") == "unchecked":
        where += "（旧査読・変更後未確認）" if issue.get("changed") else "（旧査読・未再検査）"
    return f"- {where}：{issue.get('problem')}（直し方：{issue.get('fix')}）"


class PlanStore:
    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths

    def outline(self) -> Outline | None:
        data = read_json(self.paths.outline_path)
        return Outline.model_validate(data) if data else None

    def save_outline(self, outline: Outline) -> None:
        write_json_atomic(self.paths.outline_path, outline.model_dump())

    def part(self, part_id: str) -> PartDetail | None:
        data = read_json(self.paths.part_path(part_id))
        return PartDetail.model_validate(data) if data else None

    def save_part(self, detail: PartDetail) -> None:
        write_json_atomic(self.paths.part_path(detail.part_id), detail.model_dump())

    def save_remaining(self, requirements_version: int, parts: list[str]) -> None:
        """確定前の計画で、まだ細分化していない部。失敗で終わっても続きから始めるための印。"""
        write_json_atomic(
            self.paths.unfinished_plan_path,
            {"requirements_version": requirements_version, "parts": parts},
        )

    def remaining(self, requirements_version: int) -> list[str] | None:
        """同じ要件の確定前の計画があれば、残りの部を構成の順に返す。なければ None。"""
        data = read_json(self.paths.unfinished_plan_path)
        outline = self.outline()
        if not data or outline is None or data["requirements_version"] != requirements_version:
            return None
        return [
            part.id
            for part in outline.parts
            if part.id in data["parts"] or self.part(part.id) is None
        ]

    def details(self) -> list[PartDetail]:
        outline = self.outline()
        if outline is None:
            return []
        return [d for part in outline.parts if (d := self.part(part.id)) is not None]

    def save_review(self, round_number: int, review: dict[str, Any]) -> None:
        write_json_atomic(self.paths.review_path(round_number), {"round": round_number, **review})

    def save_design(
        self, requirements_version: int, outline: dict[str, Any], parts: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """設計書の新しいバージョンを、計画の作業場（outline.json・parts/）を通さずに確定する。

        要件の変更で「一部を直す」とき（#64）。前のバージョンの「決めきれなかったこと」を引き継ぐ。
        計画からやり直すときに前のバージョンを土台にできるよう、作業場も新しいバージョンに合わせる。
        """
        versions = BookFileStore(self.paths).design_versions()
        previous = read_json(versions[-1]) if versions else {}
        number = int(versions[-1].stem[1:]) + 1 if versions else 1
        design = {
            "version": number,
            "frozen_at": now_iso(),
            "requirements_version": requirements_version,
            "outline": outline,
            "parts": parts,
            "unresolved": (previous or {}).get("unresolved", []),
        }
        write_json_atomic(self.paths.design_dir / f"v{number:03d}.json", design)
        self.save_outline(Outline.model_validate(outline))
        for part in parts:
            self.save_part(PartDetail.model_validate(part))
        self.paths.unfinished_plan_path.unlink(missing_ok=True)
        return design

    def freeze(self, requirements_version: int, issues: list[dict[str, Any]]) -> Path:
        """設計書のバージョンを確定する。実行フェーズはこのバージョンだけを読む。"""
        outline = self.outline()
        assert outline is not None
        versions = BookFileStore(self.paths).design_versions()
        number = int(versions[-1].stem[1:]) + 1 if versions else 1
        path = self.paths.design_dir / f"v{number:03d}.json"
        write_json_atomic(
            path,
            {
                "version": number,
                "frozen_at": now_iso(),
                "requirements_version": requirements_version,
                "outline": outline.model_dump(),
                "parts": [detail.model_dump() for detail in self.details()],
                "unresolved": issues,
            },
        )
        self.write_issues(number, outline, issues)
        self.paths.unfinished_plan_path.unlink(missing_ok=True)
        return path

    def write_issues(self, version: int, outline: Outline, issues: list[dict[str, Any]]) -> None:
        """止めずに進めたときの記録（決定の記録。仕上げで人が見る）。"""
        lines = [f"# 設計書 v{version:03d} で決めきれなかったこと", ""]
        if outline.assumptions:
            lines += ["## 要件書から仮定したこと", ""]
            lines += [f"- {assumption}" for assumption in outline.assumptions]
            lines.append("")
        if issues:
            lines += ["## 計画レビューの指摘で、周の上限までに直らなかったもの", ""]
            lines += [issue_line(issue) for issue in issues]
            lines.append("")
        if len(lines) == 2:
            lines.append("なし")
        self.paths.issues_path.parent.mkdir(parents=True, exist_ok=True)
        self.paths.issues_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def latest_design(self) -> dict[str, Any] | None:
        versions = BookFileStore(self.paths).design_versions()
        return json.loads(versions[-1].read_text(encoding="utf-8")) if versions else None
