import { describe, expect, it } from "vitest";
import {
  breadcrumbsFor,
  changesLink,
  chapterLink,
  legacyHashToPath,
  parseChangesSearch,
  parseStatusSearch,
  parseTraceSearch,
  sectionLink,
  settingsLink,
  statusLink,
  traceLink,
  tracesLink,
} from "./router";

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

describe("トレースの場所（#349）", () => {
  it("一覧の絞り込みは URL の search に残す（知らない値・空の値は落とす）", () => {
    expect(
      parseTraceSearch({ book: "b", chapter: "ch01", role: "", result: "nope", since: "2026-12-01", extra: 1 }),
    ).toEqual({ book: "b", chapter: "ch01", since: "2026-12-01" });
    expect(parseTraceSearch({ result: "failed", until: "12/01" })).toEqual({ result: "failed" });
  });

  it("一覧は /traces、1 つは /traces/<単位>?book=<本>", () => {
    expect(tracesLink({ book: "b", chapter: "ch01" })).toMatchObject({
      to: "/traces",
      search: { book: "b", chapter: "ch01" },
    });
    expect(traceLink("b", "s1")).toMatchObject({
      to: "/traces/$traceId",
      params: { traceId: "s1" },
      search: { book: "b" },
    });
  });

  it("全体のトレースは、トレース › 試行の名前（本の一覧の下ではない）", () => {
    expect(breadcrumbsFor({ section: "traces" })).toEqual([]);
    const crumbs = breadcrumbsFor({ section: "trace", traceBookId: "b", traceLabel: "ch01 の試行 1" });
    expect(crumbs.map((crumb) => crumb.label)).toEqual(["トレース", "ch01 の試行 1"]);
    expect(crumbs[0].link).toMatchObject({ to: "/traces", search: { book: "b" } });
    expect(crumbs[1].current).toBe(true);
  });
});

describe("状態（本をまたいで見張る。#379）", () => {
  it("待ちの種類で絞り、URL の search に残す（知らない値は落とす）", () => {
    expect(parseStatusSearch({ wait: "quota" })).toEqual({ wait: "quota" });
    expect(parseStatusSearch({ wait: "nope", extra: 1 })).toEqual({});
    expect(statusLink({ wait: "person" })).toMatchObject({ to: "/status", search: { wait: "person" } });
  });

  it("状態は全体の画面なので、パンくずを出さない", () => {
    expect(breadcrumbsFor({ section: "status" })).toEqual([]);
  });
});

describe("変更の記録（#239）", () => {
  it("記録を選ぶと URL の search に残し、記録の commit の形でなければ捨てる", () => {
    const version = "a".repeat(40);
    expect(changesLink("b", version)).toMatchObject({
      to: "/books/$bookId/changes",
      params: { bookId: "b" },
      search: { version },
    });
    expect(sectionLink("changes", "b")).toMatchObject({ to: "/books/$bookId/changes" });
    expect(parseChangesSearch({ version })).toEqual({ version });
    expect(parseChangesSearch({ version: "../x" })).toEqual({});
    expect(parseChangesSearch({})).toEqual({});
  });

  it("パンくずは、本の中の項目", () => {
    expect(breadcrumbsFor({ section: "changes", bookId: "b", bookName: "題" }).map((crumb) => crumb.label)).toEqual([
      "本の一覧",
      "題",
      "変更の記録",
    ]);
  });
});
