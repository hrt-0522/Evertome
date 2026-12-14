"""道具（Chromium・Tailwind の CLI・ビルドした画面）が要るテストの印と、ないときの扱い（#398）。

テストには `@needs_tools("chromium")` のように印を付ける（テストのファイルの全体なら
`pytestmark = needs_tools(...)`）。道具がないとき、手元では飛ばし、REQUIRE_TEST_TOOLS=1 の
ところ（CI）では落とす。決めるのは tests/conftest.py の pytest_runtest_setup。
"""

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Literal

import pytest

REQUIRE_ENV = "REQUIRE_TEST_TOOLS"

Outcome = Literal["run", "skip", "fail"]


def chromium_ready() -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    with sync_playwright() as playwright:
        return Path(playwright.chromium.executable_path).exists()


def tailwind_ready() -> bool:
    try:
        import pytailwindcss
    except ImportError:
        return False
    from evertome.generation.adapters.rendering.browser import TAILWIND_VERSION

    return Path(pytailwindcss.get_bin_path(TAILWIND_VERSION)).exists()


def web_ready() -> bool:
    """ビルドした画面があるか。git に入れないので、手元では作るか受け取る（#495）。"""
    from evertome.entrypoints.web_build import screen_dir

    return (screen_dir() / "index.html").exists()


TAILWIND_INSTALL = (
    'uv run python -c "import pytailwindcss; '
    "from evertome.generation.adapters.rendering.browser import TAILWIND_VERSION; "
    'pytailwindcss.install(TAILWIND_VERSION)"'
)

# 道具の名前 → 入っているかを確かめる関数と、入れ方
TOOLS: dict[str, tuple[Callable[[], bool], str]] = {
    "chromium": (chromium_ready, "uv run playwright install chromium"),
    "tailwind": (tailwind_ready, TAILWIND_INSTALL),
    "web": (
        web_ready,
        "cd clients/web && npm ci && npm run build（または uv run evertome web install）",
    ),
}

_ready_cache: dict[str, bool] = {}


def missing_tools(names: Iterable[str]) -> list[str]:
    """入っていない道具の名前。知らない名前は KeyError（テストの書き間違い）。"""
    missing = []
    for name in names:
        check, _ = TOOLS[name]
        if name not in _ready_cache:
            _ready_cache[name] = check()
        if not _ready_cache[name]:
            missing.append(name)
    return missing


def tools_required(environ: Mapping[str, str]) -> bool:
    return environ.get(REQUIRE_ENV) == "1"


def outcome(missing: list[str], required: bool) -> Outcome:
    if not missing:
        return "run"
    return "fail" if required else "skip"


def how_to_install(missing: list[str]) -> str:
    return "・".join(f"{name}（{TOOLS[name][1]}）" for name in missing)


def needs_tools(*names: str) -> pytest.MarkDecorator:
    return pytest.mark.needs_tools(*names)
