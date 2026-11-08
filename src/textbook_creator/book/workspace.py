"""本のフォルダの中の置き場所（1 冊 1 フォルダ。books/<本>/）。

<本>/
  book.json          本の名前・作った日・作り物で動かすか
  requirements/      要件定義（会話、下書き、versions/ の確定した版、sessions/ の生ログ）
  design/            計画フェーズの成果物
    outline.json     本の構成（部・章・用語・決まり）
    parts/<部>.json  部ごとの細分化（章の中の節・図・コード・合格の条件）
    reviews/         計画レビューの判定（周ごと）
    v001.json …      確定した設計書（版）
    issues.md        決めきれなかったこと（止めずに仮定して進めた記録）
  runs/              ループの実行の記録（トレース、チェックポイント、ログ）
    STOP             置くと、ノードの切れ目で止まる
    control.json     画面の Start・Stop の状態
"""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BookPaths:
    root: Path

    @property
    def meta_path(self) -> Path:
        return self.root / "book.json"

    @property
    def requirements_dir(self) -> Path:
        return self.root / "requirements"

    @property
    def runs_dir(self) -> Path:
        return self.root / "runs"

    @property
    def stop_file(self) -> Path:
        return self.runs_dir / "STOP"

    @property
    def control_path(self) -> Path:
        return self.runs_dir / "control.json"

    @property
    def design_dir(self) -> Path:
        return self.root / "design"

    @property
    def outline_path(self) -> Path:
        return self.design_dir / "outline.json"

    def part_path(self, part_id: str) -> Path:
        return self.design_dir / "parts" / f"{part_id}.json"

    def review_path(self, round_number: int) -> Path:
        return self.design_dir / "reviews" / f"round-{round_number:02d}.json"

    @property
    def issues_path(self) -> Path:
        return self.design_dir / "issues.md"

    def design_versions(self) -> list[Path]:
        return sorted(self.design_dir.glob("v[0-9][0-9][0-9].json"))
