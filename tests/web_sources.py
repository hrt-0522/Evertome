"""画面のソース（clients/web/src）から、使い方の文書と照らすものを取り出す（#485）。

- 画面の辞書（i18n/locales/ja.ts・en.ts）：鍵 → 言葉
- 画面の URL（routes.tsx の path を、親から順につないだもの）
- 押せるもの（ボタン・リンク・タブなど）に出す言葉の鍵
- 場所の名前（lib/router.ts の英語の定数）

TypeScript を動かさずに読むので、辞書の書き方は「鍵: "文字列"」と入れ子の { } だけを前提にする。
"""

import re
from dataclasses import dataclass
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
WEB_SOURCE = REPOSITORY / "clients" / "web" / "src"
LOCALES = WEB_SOURCE / "i18n" / "locales"

TOKEN = re.compile(
    r"""
    (?P<comment>//[^\n]*|/\*.*?\*/)
    |(?P<string>"(?:[^"\\]|\\.)*")
    |(?P<name>[A-Za-z_$][\w$]*)
    |(?P<punct>[{}:,])
    |(?P<space>\s+)
    |(?P<other>.)
    """,
    re.VERBOSE | re.DOTALL,
)


def read_dictionary(language: str) -> dict[str, str]:
    """`export const ja = { … }` を、点でつないだ鍵 → 言葉にする。"""
    source = (LOCALES / f"{language}.ts").read_text(encoding="utf-8")
    body = source[source.index("{", source.index(f"export const {language}")) :]
    tokens = [
        (match.lastgroup, match.group())
        for match in TOKEN.finditer(body)
        if match.lastgroup not in ("comment", "space")
    ]
    entries: dict[str, str] = {}
    path: list[str] = []
    pending_key: str | None = None
    for kind, text in tokens:
        if kind == "punct" and text == "{":
            if pending_key is not None:
                path.append(pending_key)
                pending_key = None
        elif kind == "punct" and text == "}":
            if not path:
                break
            path.pop()
        elif kind in ("name", "string") and pending_key is None:
            pending_key = text.strip('"')
        elif kind == "punct" and text == ":":
            continue
        elif kind == "string" and pending_key is not None:
            entries[".".join([*path, pending_key])] = text[1:-1].replace('\\"', '"')
            pending_key = None
        elif kind == "punct" and text == ",":
            pending_key = None
    return entries


def screen_paths() -> list[str]:
    """画面の URL の形（`/books/<本>/revisions` の書き方）。routes.tsx の木をたどる。"""
    source = (WEB_SOURCE / "routes.tsx").read_text(encoding="utf-8")
    routes: dict[str, tuple[str | None, str]] = {}
    for match in re.finditer(r"const (\w+) = createRoute\(\{(.*?)\}\);", source, re.DOTALL):
        name, body = match.groups()
        parent = re.search(r"getParentRoute: \(\) => (\w+)", body)
        path = re.search(r'path: "([^"]*)"', body)
        if path:
            routes[name] = (parent.group(1) if parent else None, path.group(1))

    def full_path(name: str) -> str:
        parent, path = routes[name]
        prefix = full_path(parent) if parent in routes else ""
        return (prefix.rstrip("/") + "/" + path.strip("/")).rstrip("/") or "/"

    placeholders = {
        "$bookId": "<本>",
        "$chapterId": "<章>",
        "$runId": "<実行>",
        "$docId": "<文書>",
        "$traceId": "<試行>",
        "$tab": "<タブ>",
        "/$": "/<ページ>",
    }
    paths = []
    for name in routes:
        path = full_path(name)
        for variable, placeholder in placeholders.items():
            path = path.replace(variable, placeholder)
        if path not in paths:
            paths.append(path)
    return paths


@dataclass(frozen=True)
class Control:
    """押せるものに出す言葉 1 つ。"""

    component: str
    key: str


CONTROL = re.compile(
    r"<(Button|button|Link|TabsTrigger|SelectItem|DropdownMenuItem|a)\b([\s\S]*?)</\1>"
)


def controls() -> list[Control]:
    """ボタン・リンク・タブなどの中の t("鍵") と、label={t("鍵")} を集める。"""
    found: list[Control] = []
    for path in sorted(WEB_SOURCE.rglob("*.tsx")):
        if ".test." in path.name:
            continue
        source = path.read_text(encoding="utf-8")
        keys: list[str] = []
        for match in CONTROL.finditer(source):
            keys += re.findall(r'\bt\(\s*"([\w.]+)"', match.group(0))
        keys += re.findall(r'label=\{t\("([\w.]+)"\)\}', source)
        component = path.relative_to(WEB_SOURCE).as_posix()
        found += [Control(component, key) for key in dict.fromkeys(keys)]
    return found


def place_names() -> list[str]:
    """左の案内・タブ・パンくず・ページの題に出す英語（lib/router.ts の定数）。"""
    source = (WEB_SOURCE / "lib" / "router.ts").read_text(encoding="utf-8")
    names: list[str] = []
    for constant in (
        "CHAPTER_TAB_LABELS",
        "TAB_LABELS",
        "SECTION_LABELS",
        "NAV_GROUP_LABELS",
        "SHELL_LABELS",
    ):
        block = re.search(rf"export const {constant}\b.*?= \{{(.*?)\}}", source, re.DOTALL)
        assert block, f"lib/router.ts に {constant} がない"
        names += re.findall(r'\w+: "([^"]+)"', block.group(1))
    return list(dict.fromkeys(names))
