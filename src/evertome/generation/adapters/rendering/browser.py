"""ページの CSS と図の PNG を作る（決まった手順なので、プログラムで行う）。

- CSS：Tailwind の単体の CLI（pytailwindcss がバージョンを固定して入れる）で、theme/ から作る。
  書体（Noto Sans JP）も theme/ に同梱していて、CSS と一緒に site/assets/fonts/ に写す
- 図：figures/*.html を、ヘッドレスの Chromium（Playwright）で 1280×720 の PNG にする。
  ブラウザが固まってループが止まらないよう、別のプロセスで動かし、時間で打ち切る
- 作り物の本では、どちらも作り物にする（道具を入れずに流れを試せる。adapters/fake/rendering.py）
"""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from evertome.generation.adapters.rendering import python_versions
from evertome.generation.domain.layout import BookPaths

TAILWIND_VERSION = "v3.4.17"


THEME_DIR = Path(__file__).resolve().parent / "theme"


FIGURE_TIMEOUT_SECONDS = 120  # 1 枚あたり


STYLESHEET_TIMEOUT_SECONDS = 300


def tailwind_config(paths: BookPaths) -> str:
    """テーマの設定に、この本の HTML の場所を足した設定（絶対パス）。"""
    content = [
        (paths.build_dir / "**" / "*.html").as_posix(),
        (paths.figures_dir / "**" / "*.html").as_posix(),
    ]
    theme = (THEME_DIR / "tailwind.config.js").as_posix()
    return (
        f"const theme = require({theme!r});\n"
        f"module.exports = {{ ...theme, content: {content!r} }};\n"
    )


@dataclass
class BrowserRenderer:
    figure_timeout_seconds: int = FIGURE_TIMEOUT_SECONDS
    offline: bool = False

    _checked: set[bytes] = field(default_factory=set, init=False, repr=False, compare=False)

    def probe_learning(
        self, paths: BookPaths, chapter: str, cases: list[dict[str, Any]]
    ) -> dict[str, Any]:
        try:
            result = subprocess.run(
                [sys.executable, "-m", "evertome.generation.adapters.rendering.learning"],
                input=json.dumps(
                    dict(
                        page=str(paths.page_path(chapter)),
                        assets=str(paths.stylesheet_path.parent),
                        cases=cases,
                    )
                ),
                text=True,
                capture_output=True,
                check=True,
                timeout=30 + 20 * len(cases),
            )
            return json.loads(result.stdout)
        except (ValueError, OSError, subprocess.SubprocessError):
            return dict(engine="unavailable", errors=["Chromium の操作検査を完了できませんでした"])

    def probe_stages(
        self, paths: BookPaths, chapter: str, cases: list[dict[str, Any]], pictures: Path | None
    ) -> list[str]:
        if not cases:
            return []
        job = dict(
            page=str(paths.page_path(chapter)),
            assets=str(paths.stylesheet_path.parent),
            pictures=str(pictures) if pictures else None,
            cases=cases,
        )
        try:
            result = subprocess.run(
                [sys.executable, "-m", "evertome.generation.adapters.rendering.stages"],
                input=json.dumps(job),
                text=True,
                capture_output=True,
                check=True,
                timeout=60 + 30 * len(cases),
            )
            return json.loads(result.stdout)
        except (ValueError, OSError, subprocess.SubprocessError):
            return ["【組立】動く図の検査を Chromium で完了できませんでした"]

    def verify_programs(self, worker: str, examples: list[dict[str, Any]]) -> list[str]:
        # 起動中のグラフのイベントループとは別のプロセスで、例ごとに Worker を捨てる。
        job = json.dumps(dict(worker=worker, examples=examples, offline=self.offline))
        key = hashlib.sha256(job.encode()).digest()
        if key in self._checked:
            return []
        try:
            result = subprocess.run(
                [sys.executable, "-m", "evertome.generation.adapters.rendering.lab"],
                input=job,
                capture_output=True,
                text=True,
                check=True,
                timeout=180 + 125 * len(examples),
            )
            errors = json.loads(result.stdout)
            if not errors:
                self._checked.add(key)
            return errors
        except subprocess.TimeoutExpired:
            return ["掲載例の検査が制限時間を超えました"]
        except (subprocess.CalledProcessError, ValueError) as exc:
            return [f"掲載例の検査環境を確認してください {str(exc)[-200:]}"]

    def run_versions(
        self, versions: list[str], policy: str, examples: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        return python_versions.run_versions(versions, policy, examples)

    def build_stylesheet(self, paths: BookPaths) -> list[str]:
        import pytailwindcss

        paths.stylesheet_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as temporary:
            config = Path(temporary) / "tailwind.config.js"
            config.write_text(tailwind_config(paths), encoding="utf-8")
            built = Path(temporary) / "book.css"
            try:
                pytailwindcss.run(
                    ["-c", str(config), "-i", str(THEME_DIR / "input.css"), "-o", str(built)]
                    + ["--minify"],
                    cwd=str(paths.root),
                    auto_install=not self.offline,
                    version=TAILWIND_VERSION,
                )
            except subprocess.CalledProcessError as error:
                output = (error.stderr or error.output or b"").decode("utf-8", "replace")
                return [f"CSS を作れなかった：{output.strip()[-300:]}"]
            replace_if_changed(built, paths.stylesheet_path)
        copy_fonts(paths)
        return []

    def render_figures(self, paths: BookPaths, sources: list[Path]) -> list[str]:
        if not sources:
            return []
        paths.images_dir.mkdir(parents=True, exist_ok=True)
        command = [
            sys.executable,
            "-m",
            "evertome.generation.adapters.rendering.screenshot",
            "--output-dir",
            str(paths.images_dir),
            "--timeout",
            str(self.figure_timeout_seconds),
            *(["--offline"] if self.offline else []),
            *map(str, sources),
        ]
        # ブラウザを入れる時間（初回だけ）と、1 枚ごとの時間を足した分で打ち切る
        limit = 600 + self.figure_timeout_seconds * len(sources)
        try:
            completed = subprocess.run(command, capture_output=True, text=True, timeout=limit)
        except subprocess.TimeoutExpired:
            return [f"図の書き出しが {limit} 秒で終わらなかった"]
        return [line for line in completed.stdout.splitlines() if line.strip()] + (
            [f"図の書き出しが失敗した：{completed.stderr.strip()[-300:]}"]
            if completed.returncode not in (0, 1)
            else []
        )


def replace_if_changed(built: Path, target: Path) -> None:
    """中身が変わったときだけ置き換える（変わらない CSS で図を作り直さないため）。"""
    content = built.read_bytes()
    if target.exists() and target.read_bytes() == content:
        return
    target.write_bytes(content)


def copy_fonts(paths: BookPaths) -> None:
    """テーマの書体を site/assets/fonts/ に写す（book.css が読む場所。足りないものだけ）。"""
    target_dir = paths.stylesheet_path.parent / "fonts"
    for source in sorted((THEME_DIR / "fonts").rglob("*")):
        if not source.is_file():
            continue
        target = target_dir / source.relative_to(THEME_DIR / "fonts")
        if target.exists() and target.stat().st_size == source.stat().st_size:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
