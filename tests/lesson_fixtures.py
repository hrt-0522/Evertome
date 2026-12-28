"""教材を 1 つ載せた、小さい本。"""

import json

from book_fixtures import write_text, write_two_chapter_book

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.library import Library


def lesson(tmp_path, *, link=None, **templates):
    book = Library(tmp_path / "books").create("勾配降下", simulate=True)
    paths = write_two_chapter_book(book.root)
    path = paths.design_dir / "v001.json"
    design = json.loads(path.read_text())
    design["outline"]["parts"][0]["chapters"].pop()
    paths.references_path("ch02").unlink()
    point = dict(
        topic="更新",
        goal="学習率の影響を理解",
        reason="数値を比較",
        fallback="表で比較",
        kinds=list(templates),
        **({"link": link} if link else {}),
        **templates,
    )
    section = dict(id="1.1", title="勾配降下", points=[point])
    chapter = dict(chapter_id="ch01", sections=[section], acceptance=["更新式を説明"])
    design["parts"] = [dict(part_id="p1", chapters=[chapter])]
    path.write_text(json.dumps(design))
    write_text(
        paths.draft_path("ch01"),
        "<h2>1.1　勾配降下</h2><p>損失 x² の勾配は 2x。学習率を掛けて引きます{{DOC}}。</p>"
        "<!--material:1.1:1-->",
    )
    return open_book(book.root)
