import { describe, expect, it } from "vitest";
import { breadcrumbsFor, chapterLink, sectionLink, settingsLink, legacyHashToPath } from "./router";

describe("legacyHashToPath（古い #/ のブックマークを新しいパスへ。#353）", () => {
  it.each([
    ["#/", "/books"],
    ["#/books/ai-ml-intro", "/books/ai-ml-intro"],
    ["#/books/ai-ml-intro/intake", "/books/ai-ml-intro/requirements"],
    ["#/books/ai-ml-intro/docs", "/books/ai-ml-intro/documents"],
    ["#/books/ai-ml-intro/docs/design", "/books/ai-ml-intro/documents/design"],
    ["#/books/ai-ml-intro/runs", "/books/ai-ml-intro/runs"],
    ["#/books/ai-ml-intro/runs/r1/trace", "/books/ai-ml-intro/runs/r1/trace"],
    ["#/books/ai-ml-intro/runs/r1", "/books/ai-ml-intro/runs/r1/overview"],
    ["#/books/ai-ml-intro/revise", "/books/ai-ml-intro/revisions"],
    ["#/books/ai-ml-intro/outputs", "/books/ai-ml-intro/outputs"],
    ["#/books/ai-ml-intro/finish", "/books/ai-ml-intro/finish"],
    ["#/books/ai-ml-intro/ledger", "/books/ai-ml-intro/ledger"],
    ["#/books/ai-ml-intro/links", "/books/ai-ml-intro/links"],
    ["#/books/%E6%9C%AC", "/books/%E6%9C%AC"],
  ])("%s → %s", (hash, path) => {
    expect(legacyHashToPath(hash)).toBe(path);
  });

  it("ハッシュがなければ何もしない", () => {
    expect(legacyHashToPath("")).toBeNull();
    expect(legacyHashToPath("#")).toBeNull();
  });
});

describe("sectionLink（本の中の項目へのリンク。#360）", () => {
  it("公開と本の設定のパス", () => {
    expect(sectionLink("releases", "b")).toMatchObject({ to: "/books/$bookId/releases", params: { bookId: "b" } });
    expect(sectionLink("bookSettings", "b")).toMatchObject({ to: "/books/$bookId/settings", params: { bookId: "b" } });
  });

  it("全体の設定のパス", () => {
    expect(settingsLink()).toMatchObject({ to: "/settings" });
  });
});

describe("章のリンク（#359）", () => {
  it("章の一覧と、章 1 つのタブ", () => {
    expect(sectionLink("chapters", "b")).toMatchObject({ to: "/books/$bookId/chapters", params: { bookId: "b" } });
    expect(chapterLink("b", "ch03")).toMatchObject({
      to: "/books/$bookId/chapters/$chapterId/$tab",
      params: { bookId: "b", chapterId: "ch03", tab: "draft" },
    });
    expect(chapterLink("b", "ch03", "rounds")).toMatchObject({ params: { tab: "rounds" } });
  });

  it("章 1 つのパンくずは 章 › 章の ID › タブ", () => {
    const crumbs = breadcrumbsFor({
      section: "chapter",
      bookId: "b",
      bookName: "題",
      chapterId: "ch03",
      chapterTab: "rounds",
    });
    expect(crumbs.map((crumb) => crumb.label)).toEqual(["本の一覧", "題", "章", "ch03", "試行と判定"]);
    expect(crumbs[2].link).toMatchObject({ to: "/books/$bookId/chapters" });
  });
});

describe("breadcrumbsFor（パンくず。名前は左の案内と同じ）", () => {
  it("本の一覧にはパンくずを出さない", () => {
    expect(breadcrumbsFor({ section: "books" })).toEqual([]);
  });

  it("本の概要は、本の一覧 › 本の題", () => {
    const crumbs = breadcrumbsFor({ section: "book", bookId: "b", bookName: "題" });
    expect(crumbs.map((crumb) => crumb.label)).toEqual(["本の一覧", "題"]);
    expect(crumbs.at(-1)?.current).toBe(true);
  });

  it("実行の中は、実行 › 実行の ID › タブ", () => {
    const crumbs = breadcrumbsFor({ section: "run", bookId: "b", bookName: "題", runId: "r1", tab: "trace" });
    expect(crumbs.map((crumb) => crumb.label)).toEqual(["本の一覧", "題", "実行", "r1", "トレース"]);
  });

  it("設計書を選んでいれば、その文書の名前まで", () => {
    const crumbs = breadcrumbsFor({ section: "docs", bookId: "b", bookName: "題", docId: "design" });
    expect(crumbs.map((crumb) => crumb.label)).toEqual(["本の一覧", "題", "設計書", "design"]);
  });

  it("公開と本の設定は、本の中の項目（#360）", () => {
    expect(breadcrumbsFor({ section: "releases", bookId: "b", bookName: "題" }).map((crumb) => crumb.label)).toEqual([
      "本の一覧",
      "題",
      "公開",
    ]);
    expect(
      breadcrumbsFor({ section: "bookSettings", bookId: "b", bookName: "題" }).map((crumb) => crumb.label),
    ).toEqual(["本の一覧", "題", "本の設定"]);
  });

  it("全体の設定は、本の一覧と同じ段なのでパンくずを出さない（#360）", () => {
    expect(breadcrumbsFor({ section: "settings" })).toEqual([]);
  });

  it("題が読めていなければ ID を出す", () => {
    const crumbs = breadcrumbsFor({ section: "revise", bookId: "b" });
    expect(crumbs.map((crumb) => crumb.label)).toEqual(["本の一覧", "b", "修正"]);
  });
});
