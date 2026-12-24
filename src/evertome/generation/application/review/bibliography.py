"""出典の原稿検査と組み立てた一覧の照合。章の検査と再構築で共有する。"""

from evertome.generation.application.site.pages import CITATION, read_references, reference_item
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.review import references as bibliography


def manual_sections(fragment: str) -> list[str]:
    return [
        f"本文に「{title}」の節がある（参考文献の一覧はプログラムが作る。本文には書かない）"
        for title in bibliography.headings(fragment)
        if bibliography.reference_title(title)
    ]


def check_references(paths: BookPaths, chapter_id: str, fragment: str, problems: list[str]) -> None:
    references_path = paths.references_path(chapter_id)
    if not references_path.exists():
        return
    references, reference_problems = read_references(references_path.read_text(encoding="utf-8"))
    problems += reference_problems
    listed = {reference.key: reference for reference in references}
    cited = set(CITATION.findall(fragment))
    if not cited:
        problems.append("本文に出典（{{キー}}）が 1 つもない")
    for key in sorted(cited - listed.keys()):
        problems.append(f"本文の出典 {key} が references.tsv にない")
    # 同じキーは本全体で同じ資料を指す（ほかの章の references.tsv と照らす）
    for other in sorted(paths.manuscript_dir.glob("*/references.tsv")):
        if other.parent.name == chapter_id:
            continue
        others, _ = read_references(other.read_text(encoding="utf-8"))
        for reference in others:
            mine = listed.get(reference.key)
            if mine and set(mine.urls) != set(reference.urls):
                problems.append(
                    f"出典のキー {reference.key} が {other.parent.name} では別の URL を指している"
                    "（同じ資料なら URL をそろえ、別の資料ならキーを変える）"
                )


def check_bibliography(paths: BookPaths, chapter: str, page: str) -> list[str]:
    draft = paths.draft_path(chapter)
    table = paths.references_path(chapter)
    if not draft.is_file() or not table.is_file():
        return []
    text = draft.read_text(encoding="utf-8")
    refs, errors = read_references(table.read_text(encoding="utf-8"))
    listed = {r.key: r for r in refs}
    keys = CITATION.findall(text)
    if (
        errors
        or not keys
        or not set(keys) <= listed.keys()
        or any(map(bibliography.reference_title, bibliography.headings(text)))
    ):
        return []  # 原稿・TSV の誤りは check_references と check_headings が扱う
    missing = [
        f"参考文献 {r.key} の画像がない"
        for r in refs
        for url in r.urls
        if (m := bibliography.LOCAL_IMAGE.fullmatch(url))
        and not (paths.images_dir / m[1]).is_file()
    ]
    order = {key: n for n, key in enumerate(dict.fromkeys(keys), 1)}
    items = [reference_item(n, listed[key]) for key, n in order.items()]
    return missing + bibliography.page_errors(page, [order[key] for key in keys], items)


def rebuilt_errors(paths: BookPaths, chapter: str) -> list[str]:
    page = paths.page_path(chapter)
    if not page.is_file():
        return [f"{chapter} の完成ページがありません"]
    fragment = paths.draft_path(chapter).read_text(encoding="utf-8")
    problems = manual_sections(fragment)
    # 引用も資料表も使わない旧原稿は従来どおり組み直せる。
    if not paths.references_path(chapter).exists():
        if CITATION.search(fragment):
            problems.append(f"{chapter} の references.tsv がない")
        return problems
    check_references(paths, chapter, fragment, problems)
    return problems + check_bibliography(paths, chapter, page.read_text(encoding="utf-8"))
