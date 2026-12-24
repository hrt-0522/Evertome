"""原稿の禁止事項と組立後に必要なものは異なる。"""

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.app import respond
from evertome.generation.application.checks import machine_check
from evertome.generation.application.site import pages
from evertome.generation.application.site.rebuild import build_site_from_sources

from ..phases.revise.test_revise_loop import written_book


async def test_scope_in_acceptance(book, run_plan):
    attempts = []

    def agent(options, prompt, services):
        data = respond(options, prompt, services)
        role = options.output_format["schema"]["title"]
        if role == "PartDetail" and data["part_id"] == "p1":
            attempts.append(prompt)
            rule = (
                "参考文献・参考資料の節がない"
                if len(attempts) == 1
                else "原稿に参考文献の節がない。完成ページには自動生成の参考文献が一つある"
            )
            data["chapters"][0]["acceptance"].append(rule)
        if role == "PlanReview":
            data["errors"] = []
        return data

    await run_plan(book, agent)
    assert len(attempts) == 2 and "acceptance" in attempts[1] and "完成ページ" in attempts[1]
    assert not open_book(book).plan.latest_design()["unresolved"]


async def test_final_page_requires_matching_references(book, run_plan, monkeypatch):
    paths = await written_book(book, run_plan)
    services = open_book(book)

    def check():
        return machine_check(services, "ch01")

    assert not check()
    assert not build_site_from_sources(services)
    section = pages.references_section
    for n in (0, 2):
        monkeypatch.setattr(
            pages, "references_section", lambda *args, count=n: section(*args) * count
        )
        assert any("【組立】" in message and "参考文献" in message for message in check())
        assert any("【組立】" in msg for msg in build_site_from_sources(services))
    monkeypatch.setattr(pages, "references_section", section)
    draft = paths.draft_path("ch01")
    original = draft.read_text()
    draft.write_text(original + "<h2>1.9 参考資料</h2>")
    assert any("本文に" in msg and "参考資料" in msg for msg in check())
    draft.write_text(original)
    refs = paths.references_path("ch01")
    import re

    original_table = refs.read_text()
    refs.write_text(re.sub(r"https://[^\s]+", "../images/missing.svg", original_table))
    assert any("画像がない" in msg for msg in check())
    assert any("画像がない" in msg for msg in build_site_from_sources(services))
    refs.write_text(original_table)
    refs.write_text(refs.read_text().replace("https://", "javascript:"))
    assert any("URL" in msg for msg in check())
    assert any("URL" in msg for msg in build_site_from_sources(services))
    refs.unlink()
    assert any("references.tsv" in msg for msg in check())


def test_private_source_urn_matches_its_key():
    def errors(key, uri):
        return pages.read_references(f"{key}\tTitle\tSource\t{uri}\t2026-01-01")[1]

    key = "SRC-123456789abcdef0"
    assert not errors(key, "urn:evertome:" + key)
    assert errors("SRC-0000000000000000", "urn:evertome:" + key)
    assert errors("other", "urn:evertome:other")
    assert errors(key, "../images/../../private.svg")
    assert errors(key, "javascript:bad")
