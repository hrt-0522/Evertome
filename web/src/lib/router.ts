import { linkOptions } from "@tanstack/react-router";

/**
 * 画面の場所（ふつうのパス。#353、ADR 0048、docs/design/ui.md 4 節）。
 * ルートの木は routes.tsx にある。ここには、ページへのリンクの作り方と、パンくずと、
 * 古い #/ のブックマークの読み替えを置く。
 *   /books                                 本の一覧
 *   /books/<本>                            本の概要（状態と Start・Stop）
 *   /books/<本>/requirements               要件定義
 *   /books/<本>/documents[/<文書>]         設計書
 *   /books/<本>/chapters                   章の一覧
 *   /books/<本>/chapters/<章>/<タブ>       章 1 つ（原稿・試行と判定・修正項目）
 *   /books/<本>/runs                       実行の一覧
 *   /books/<本>/runs/<実行>/<タブ>         実行の中身
 *   /books/<本>/finish                     仕上げ
 *   /books/<本>/revisions                  修正
 *   /books/<本>/ledger                     決めごと台帳
 *   /books/<本>/links                      参照したリンク
 *   /books/<本>/outputs                    成果物（本を読む・書き出し・採点）
 *   /books/<本>/releases                   公開（テスト公開・公開・戻す、バージョンの記録と控え）
 *   /books/<本>/settings                   本の設定（名前・ID・コードの検証・データの置き場・本を消す）
 *   /settings                              全体の設定（エージェントのログイン・公開の設定・サーバー）
 */

export type Tab = "overview" | "trace" | "metrics" | "roles" | "domain";
export const TABS: Tab[] = ["overview", "trace", "metrics", "roles", "domain"];

/** 章 1 つの中のタブ（#359）。トレースのタブは、トレースを仕事の単位で読めるようになってから足す（#349） */
export type ChapterTab = "draft" | "rounds" | "revisions";
export const CHAPTER_TABS: ChapterTab[] = ["draft", "rounds", "revisions"];
export const CHAPTER_TAB_LABELS: Record<ChapterTab, string> = {
  draft: "原稿",
  rounds: "試行と判定",
  revisions: "修正項目",
};

export const TAB_LABELS: Record<Tab, string> = {
  overview: "概要",
  trace: "トレース",
  metrics: "メトリクス",
  roles: "役とスキル",
  domain: "本の状態",
};

/** 左の案内の項目（画面の中の名前。チャット欄にも今いるページとして渡す） */
export type Section =
  | "books"
  | "settings"
  | "book"
  | "intake"
  | "docs"
  | "chapters"
  | "chapter"
  | "runs"
  | "run"
  | "outputs"
  | "releases"
  | "finish"
  | "revise"
  | "ledger"
  | "links"
  | "bookSettings";

/** 左の案内・パンくず・見出しで同じ名前を使う（ui.md 5 節） */
export const SECTION_LABELS: Record<Exclude<Section, "books" | "settings" | "book" | "run" | "chapter">, string> = {
  intake: "要件定義",
  docs: "設計書",
  chapters: "章",
  runs: "実行",
  outputs: "成果物",
  releases: "公開",
  finish: "仕上げ",
  revise: "修正",
  ledger: "決めごと台帳",
  links: "参照したリンク",
  bookSettings: "本の設定",
};

export function booksLink() {
  return linkOptions({ to: "/books" });
}

export function settingsLink() {
  return linkOptions({ to: "/settings" });
}

export function bookLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId", params: { bookId } });
}

export function intakeLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId/requirements", params: { bookId } });
}

export function documentsLink(bookId: string, docId?: string) {
  return docId
    ? linkOptions({ to: "/books/$bookId/documents/$docId", params: { bookId, docId } })
    : linkOptions({ to: "/books/$bookId/documents", params: { bookId } });
}

export function chaptersLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId/chapters", params: { bookId } });
}

export function chapterLink(bookId: string, chapterId: string, tab: ChapterTab = "draft") {
  return linkOptions({
    to: "/books/$bookId/chapters/$chapterId/$tab",
    params: { bookId, chapterId, tab },
  });
}

export function runsLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId/runs", params: { bookId } });
}

export function runLink(bookId: string, runId: string, tab: Tab = "overview") {
  return linkOptions({ to: "/books/$bookId/runs/$runId/$tab", params: { bookId, runId, tab } });
}

export function outputsLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId/outputs", params: { bookId } });
}

export function releasesLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId/releases", params: { bookId } });
}

export function bookSettingsLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId/settings", params: { bookId } });
}

export function finishLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId/finish", params: { bookId } });
}

export function revisionsLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId/revisions", params: { bookId } });
}

export function ledgerLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId/ledger", params: { bookId } });
}

export function linksLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId/links", params: { bookId } });
}

/** 本の中の項目へのリンク（左の案内とパンくずが使う） */
export function sectionLink(section: keyof typeof SECTION_LABELS, bookId: string) {
  switch (section) {
    case "intake":
      return intakeLink(bookId);
    case "docs":
      return documentsLink(bookId);
    case "chapters":
      return chaptersLink(bookId);
    case "runs":
      return runsLink(bookId);
    case "outputs":
      return outputsLink(bookId);
    case "finish":
      return finishLink(bookId);
    case "revise":
      return revisionsLink(bookId);
    case "ledger":
      return ledgerLink(bookId);
    case "links":
      return linksLink(bookId);
    case "releases":
      return releasesLink(bookId);
    case "bookSettings":
      return bookSettingsLink(bookId);
  }
}

/** ページへのリンク（Link に広げて渡す） */
export type PageLink =
  | ReturnType<typeof booksLink>
  | ReturnType<typeof settingsLink>
  | ReturnType<typeof bookLink>
  | ReturnType<typeof documentsLink>
  | ReturnType<typeof runLink>
  | ReturnType<typeof chapterLink>
  | ReturnType<typeof sectionLink>;

/** 書き出した本（site/）のページ。API が本のフォルダから出す（画面の外なので、ふつうの a で開く） */
export function siteHref(bookId: string, path = "index.html"): string {
  return `/api/v1/books/${encodeURIComponent(bookId)}/site/${path}`;
}

// ---- パンくず ---------------------------------------------------------------

export interface Crumb {
  label: string;
  link?: PageLink;
  /** 今いるページ（リンクにせず、aria-current を付ける） */
  current?: boolean;
}

export interface PlaceInBook {
  section: Section;
  bookId?: string;
  bookName?: string;
  runId?: string;
  tab?: Tab;
  docId?: string | null;
  chapterId?: string;
  chapterTab?: ChapterTab;
}

/** パンくず。本の一覧より下のページに出す。名前は左の案内と同じにする（ui.md 5 節） */
export function breadcrumbsFor(place: PlaceInBook): Crumb[] {
  const { section, bookId } = place;
  if (section === "books" || section === "settings" || !bookId) return [];
  const crumbs: Crumb[] = [
    { label: "本の一覧", link: booksLink() },
    { label: place.bookName ?? bookId, link: bookLink(bookId) },
  ];
  if (section === "chapter") {
    crumbs.push({ label: SECTION_LABELS.chapters, link: chaptersLink(bookId) });
    if (place.chapterId) {
      crumbs.push({ label: place.chapterId, link: chapterLink(bookId, place.chapterId) });
      crumbs.push({ label: CHAPTER_TAB_LABELS[place.chapterTab ?? "draft"] });
    }
  } else if (section === "run") {
    crumbs.push({ label: SECTION_LABELS.runs, link: runsLink(bookId) });
    if (place.runId) {
      crumbs.push({ label: place.runId, link: runLink(bookId, place.runId) });
      crumbs.push({ label: TAB_LABELS[place.tab ?? "overview"] });
    }
  } else if (section !== "book") {
    crumbs.push({ label: SECTION_LABELS[section], link: sectionLink(section, bookId) });
    if (section === "docs" && place.docId) crumbs.push({ label: place.docId });
  }
  const last = crumbs[crumbs.length - 1];
  crumbs[crumbs.length - 1] = { label: last.label, current: true };
  return crumbs;
}

// ---- 古い #/ のブックマーク ---------------------------------------------------

const LEGACY_VIEWS: Record<string, string> = {
  intake: "requirements",
  docs: "documents",
  revise: "revisions",
  runs: "runs",
  outputs: "outputs",
  finish: "finish",
  ledger: "ledger",
  links: "links",
};

/**
 * 古い `#/books/...` の場所を、新しいパスに読み替える（ブックマークを壊さない）。
 * ハッシュがないときは null。読めない形は本の一覧へ。
 */
export function legacyHashToPath(hash: string): string | null {
  const body = hash.replace(/^#\/?/, "");
  if (!hash.startsWith("#") || (body === "" && hash !== "#/")) return null;
  const parts = body.split("/").filter(Boolean);
  if (parts[0] !== "books" || !parts[1]) return "/books";
  const book = `/books/${parts[1]}`;
  const view = parts[2];
  if (!view) return book;
  if (view === "runs" && parts[3]) {
    const tab = (TABS as string[]).includes(parts[4] ?? "") ? parts[4] : "overview";
    return `${book}/runs/${parts[3]}/${tab}`;
  }
  const next = LEGACY_VIEWS[view];
  if (!next) return book;
  if (view === "docs" && parts[3]) return `${book}/documents/${parts[3]}`;
  return `${book}/${next}`;
}
