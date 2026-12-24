"""原稿・章の完成ページ・計画に共通の出典の責務。"""

import re
from html import unescape
from urllib.parse import urlsplit

HEADINGS = ("参考文献", "参考資料", "出典一覧")
GUIDE = (
    "原稿 draft.html には本文の出典キーを置き、根拠は references.tsv に登録。"
    "原稿に参考文献・参考資料の節や一覧を手書きしない。完成ページには引用順の自動一覧が一つ必要。"
    "一覧が正常なら削除を求めない。acceptance で「節がない」とする場合は原稿に限ると明記する。"
    "一次資料と主張の対応、欠損・重複・無効な出典は引き続き検査する。"
)


def ambiguous(rule: str) -> bool:
    for sentence in re.split(r"[。！？;；\n]", rule):
        if not any(title in sentence for title in HEADINGS):
            continue
        if re.search(r"手書き|重複|二重|手動", sentence):
            continue
        if re.search(
            r"(?:節|一覧|参考文献|参考資料|出典一覧)(?:がない|はない|なし|を設けない|を置かない|を含めない|を作らない|を書かない|を禁止)",
            sentence,
        ):
            if re.search(r"完成ページ|組立後|組み立て後|配信ページ", sentence) or not re.search(
                r"原稿|draft[.]html|本文", sentence
            ):
                return True
    return False


def source_uri(key: str) -> str:
    return f"urn:evertome:{key}"


LOCAL_IMAGE = re.compile(r"\.\./images/([\w-][\w.-]*\.(?:svg|png|jpe?g|webp|gif))", re.I)


def valid_url(url: str, key: str) -> bool:
    if LOCAL_IMAGE.fullmatch(url):
        return True
    if url == source_uri(key):
        return bool(re.fullmatch(r"SRC-[0-9a-f]{16}", key))
    try:
        parts = urlsplit(url)
        return (
            parts.scheme in {"http", "https"}
            and bool(parts.hostname)
            and parts.port != 0
            and not any(c.isspace() for c in url)
        )
    except ValueError:
        return False


def headings(text: str) -> list[str]:
    return [
        unescape(re.sub("<[^>]+>", "", title)).strip()
        for title in re.findall(r"<h[1-6]\b[^>]*>(.*?)</h[1-6]>", text, re.I | re.S)
    ]


def reference_title(text: str) -> bool:
    return any(word in text for word in HEADINGS)


def page_errors(page: str, numbers: list[int], items: list[str]) -> list[str]:
    """本文にある全引用と、完成ページの対応するリンク・自動一覧を照合する。"""
    links = re.findall(r'href="#ref-(\d+)"', page)
    ids = re.findall(r'id="ref-(\d+)"', page)
    if (
        links != list(map(str, numbers))
        or ids != [str(i + 1) for i in range(len(items))]
        or page.count('id="references"') != 1
        or page.count('<ol class="references">') != 1
        or page.count('<h2 id="references">参考文献</h2>') != 1
        or not all(item in page for item in items)
    ):
        return ["【組立】完成ページの参考文献の欠損・重複または本文の出典との不一致"]
    return []
