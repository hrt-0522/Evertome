"""既刊を開かず、模擬の設計書と本文から配布用の教材を作る。"""

import argparse
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from evertome.common.files import write_json_atomic
from evertome.contracts.delivery import ReleaseBook, ReleaseMetadata, build_release, extract_release
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.library import Library
from evertome.generation.application.checks import machine_check
from evertome.generation.application.site.rebuild import build_site_from_sources
from evertome.generation.domain.design import Outline, PartDetail


def example(target: Path) -> None:
    if target.exists():
        raise FileExistsError("新しい出力先を指定してください")
    title = "勾配降下のしくみ"
    gradient = dict(start=4, rate=0.25, steps=4, expected=0.25)
    point = dict(
        topic="学習率を変えると、損失はどう動く？",
        goal="更新を4回繰り返し、原点に近づく場合と、原点から遠ざかる場合を見分けます。",
        reason="同じ出発点で学習率だけを変え、更新の向きと幅を比べる",
        fallback="初期例の25%では、位置は毎回半分に、損失は4分の1になります。"
        "150%では、原点を飛び越えるたびに距離が2倍になります。",
        kinds=["editor", "animation", "svg", "video"],
        link="rate-percent",
        editor=dict(language="python-int-v1", source="rate = 25\nprint(rate)", expected="25"),
        animation=gradient,
        svg=dict(
            labels=["傾き 2x を求める", "学習率を掛ける", "現在の x から引く"],
            description="位置を更新する3つの手順",
        ),
        video=dict(gradient=gradient, description="点が原点に近づく様子を字幕で追いましょう。"),
    )
    outline = Outline.model_validate(
        dict(
            title=title,
            summary="二乗の損失を小さくする",
            parts=[
                dict(
                    id="p1",
                    title="最適化の基礎",
                    goal=point["goal"],
                    chapters=[dict(id="ch01", title=title, scope="学習率の影響")],
                )
            ],
        )
    )
    detail = PartDetail.model_validate(
        dict(
            part_id="p1",
            chapters=[
                dict(
                    chapter_id="ch01",
                    sections=[dict(id="1.1", title="学習率と収束", points=[point])],
                    acceptance=[point["goal"]],
                )
            ],
        )
    )
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        book = Library(root / "books").create(title)
        services = open_book(book.root)
        paths = services.paths
        write_json_atomic(
            paths.design_dir / "v001.json",
            dict(
                version=1,
                requirements_version=1,
                outline=outline.model_dump(),
                parts=[detail.model_dump()],
            ),
        )
        draft = paths.draft_path("ch01")
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(
            "<h2>1.1　学習率と収束</h2><p>損失を x² とすると、傾きは 2x です。"
            "更新手順{{FLOW}}に沿って、"
            "x = 4 から出発して、コードの 25 を 150 に変えてみましょう。</p>"
            "<!--material:1.1:1-->",
            encoding="utf-8",
        )
        paths.references_path("ch01").write_text(
            "FLOW\t更新の手順\t本章の図\t../images/lesson-ch01-1.1-1.svg\t2026-12-21\n",
            encoding="utf-8",
        )
        problems = machine_check(services, "ch01")
        if problems:
            raise ValueError(problems)
        problems = build_site_from_sources(services)
        if problems:
            raise ValueError(problems)
        package = root / "example.tar"
        build_release(
            paths.site_dir,
            package,
            book=ReleaseBook(
                id="example",
                slug="example",
                title=title,
                git_version=subprocess.check_output(
                    ["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parent, text=True
                ).strip(),
            ),
            metadata=ReleaseMetadata(),
            service_version="1",
            built_at=datetime.now(UTC),
        )
        extract_release(package, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    example(parser.parse_args().target)
