"""運用者が投入する版付きの原文と転置索引。閲覧主体はサーバー側で固定する。"""

import re
import sqlite3
from contextlib import closing
from pathlib import Path

from evertome.generation.domain.sources import Evidence, Route, matches


def terms(text: str) -> set[str]:
    return {
        word[i : i + 2]
        for word in re.findall(r"\w+", text.casefold())
        for i in range(max(1, len(word) - 1))
    }


class Index:
    def __init__(self, path: Path, reader: str):
        self.path = path
        self.reader = reader

    def put(
        self, collection: str, doc: str, version: str, readers: list[str], pages: list[str]
    ) -> None:
        if not all(re.fullmatch(r"[\w.-]{1,100}", s) for s in (collection, doc, version)):
            raise ValueError("資料群・資料 ID・版を確認してください")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS acl(c,d,reader,PRIMARY KEY(c,reader,d));
                CREATE TABLE IF NOT EXISTS original(c,d,v,loc,body,PRIMARY KEY(c,d,loc));
                CREATE TABLE IF NOT EXISTS postings(c,d,loc,term,PRIMARY KEY(c,d,term,loc));
            """)
            self.remove(db, collection, doc)
            db.executemany("INSERT INTO acl VALUES(?,?,?)", [(collection, doc, r) for r in readers])
            for n, page in enumerate(pages, 1):
                for i in range(0, len(page), 760):
                    loc = f"{n}.{i // 760 + 1}"
                    body = page[i : i + 800]
                    db.execute(
                        "INSERT INTO original VALUES(?,?,?,?,?)",
                        (collection, doc, version, loc, body),
                    )
                    db.executemany(
                        "INSERT INTO postings VALUES(?,?,?,?)",
                        [(collection, doc, loc, t) for t in terms(body)],
                    )

    @staticmethod
    def remove(db: sqlite3.Connection, collection: str, doc: str) -> None:
        for table in ("acl", "original", "postings"):
            db.execute(f"DELETE FROM {table} WHERE c=? AND d=?", (collection, doc))

    def delete(self, collection: str, doc: str) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            self.remove(db, collection, doc)

    def search(self, route: Route, question: str) -> list[Evidence]:
        keys = sorted(terms(question))[:128]
        try:
            with closing(sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)) as db:
                if not db.execute(
                    "SELECT 1 FROM acl WHERE c=? AND reader=?", (route.target, self.reader)
                ).fetchone():
                    raise PermissionError
                if not keys:
                    return []
                rows = db.execute(
                    f"""
                    SELECT d,v,loc,body FROM acl JOIN postings USING(c,d)
                    JOIN original USING(c,d,loc)
                    WHERE c=? AND reader=? AND term IN ({",".join("?" for _ in keys)})
                    GROUP BY d,loc ORDER BY count(*) DESC,d,loc LIMIT 4""",
                    (route.target, self.reader, *keys),
                )
                return [Evidence(route, *row) for row in rows if matches(question, row[3])]
        except sqlite3.Error as exc:
            raise OSError from exc
