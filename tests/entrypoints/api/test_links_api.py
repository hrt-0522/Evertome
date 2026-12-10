"""見に行ったリンクの API：本ごとの一覧と、本をまたいだ一覧（#168）。"""

from link_log_fixtures import fetch_call, reply, write_run


def make_book(library, name: str, url: str, cited: bool) -> str:
    book = library.create(name)
    root = book.paths.root
    write_run(
        root,
        "citation_reviewer-aaa",
        fetch_call("toolu_1", url, "2026-12-01T00:00:00+00:00")
        + reply("toolu_1", "本文")
        + fetch_call("toolu_2", "https://down.example.org", "2026-12-02T00:00:00+00:00")
        + reply("toolu_2", "connect ECONNREFUSED", is_error=True),
        chapter_id="ch02",
    )
    if cited:
        chapter = root / "manuscript" / "ch02"
        chapter.mkdir(parents=True)
        (chapter / "references.tsv").write_text(
            "キー\t題\t発行元と日付\tURL\t確認日\t補足\n"
            f"docs-a\tA の文書\tExample\t{url}\t2026-12-01\t\n"
            "never\t見に行っていない文書\tExample\thttps://never.example.org\t2026-11-01\t\n",
            encoding="utf-8",
        )
    return book.id


def test_book_links_show_each_url_with_its_result_role_and_chapter(client, library):
    book_id = make_book(library, "リンクの本", "https://docs.example.org/a", cited=True)
    response = client.get(f"/api/v1/books/{book_id}/links")
    assert response.status_code == 200
    body = response.json()
    assert body["totals"]["fetches"] == 2
    assert body["totals"]["outcomes"]["取れた"] == 1
    assert body["totals"]["outcomes"]["失敗"] == 1
    assert body["totals"]["cited"] == 2
    assert body["totals"]["cited_unvisited"] == 1
    assert body["roles"] == {"citation_reviewer": 2}
    links = {link["target"]: link for link in body["links"]}
    cited = links["https://docs.example.org/a"]
    assert (cited["visits"], cited["cited"], cited["title"]) == (1, True, "A の文書")
    assert cited["places"] == ["ch02"]
    failed = links["https://down.example.org"]
    assert (failed["last_outcome"], failed["last_detail"]) == ("失敗", "connect ECONNREFUSED")
    assert links["https://never.example.org"]["visits"] == 0
    # 開いたら、記録が本のフォルダに残る（バージョンの記録に入る）
    assert (library.get(book_id).paths.root / "research" / "visits.jsonl").exists()


def test_library_links_merge_books_by_url(client, library):
    first = make_book(library, "一冊目", "https://docs.example.org/a", cited=False)
    second = make_book(library, "二冊目", "https://docs.example.org/a", cited=False)
    body = client.get("/api/v1/links").json()
    links = {link["target"]: link for link in body["links"]}
    assert sorted(links["https://docs.example.org/a"]["books"]) == sorted([first, second])
    assert links["https://docs.example.org/a"]["visits"] == 2


def test_unknown_book_is_404(client):
    assert client.get("/api/v1/books/nothing/links").status_code == 404
