import { linkOptions } from "@tanstack/react-router";

/**
 * 画面の場所（ふつうのパス。#353、ADR 0048、docs/design/ui.md 4 節）。
 * ルートの木は routes.tsx にある。ここには、ページへのリンクの作り方と、パンくずと、
 * 古い #/ のブックマークの読み替えを置く。
 *   /                                      Console Home（全部の本と 4 つの基盤の今。#515）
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
 *   /books/<本>/outputs                    成果物（本を読む・書き出し）
 *   /books/<本>/scores                     採点（評価の基盤。#511）
 *   /books/<本>/releases                   公開（テスト公開・公開・戻す、バージョンの記録と控え）
 *   /books/<本>/changes?version=<記録>     変更の記録（記録ごとに直した章と本文の差分。#239）
 *   /books/<本>/settings                   本の設定（名前・ID・コードの検証・データの置き場・本を消す）
 *   /settings                              全体の設定（エージェントのログイン・公開の設定・サーバー）
 *   /status?wait=<待ち>                    状態（全部の本を見張る。#379）
 *   /traces?book=<本>&chapter=…            トレース（仕事の単位の一覧。本を選ばなければ全部の本。絞り込みは search に残す）
 *   /traces/<単位>?book=<本>               トレース 1 つ（章の 1 試行など）
 *   /generation・/evaluation・/observability・/delivery  基盤のトップ（#511、ADR 0099）
 *   /guide[/<ページ>]                      ユーザーガイド（同梱の使い方。<ページ> は .md を除いた場所。#487）
 */

export type Tab = "overview" | "trace" | "metrics" | "roles" | "domain";
export const TABS: Tab[] = ["overview", "trace", "metrics", "roles", "domain"];

/** 章 1 つの中のタブ（#359）。この章のトレースは、全体のトレースへ章で絞って飛ぶ（#349、ui.md 2 節） */
export type ChapterTab = "draft" | "rounds" | "revisions";
export const CHAPTER_TABS: ChapterTab[] = ["draft", "rounds", "revisions"];
export const CHAPTER_TAB_LABELS: Record<ChapterTab, string> = {
  draft: "Draft",
  rounds: "Attempts",
  revisions: "Revisions",
};

export const TAB_LABELS: Record<Tab, string> = {
  overview: "Overview",
  trace: "Trace",
  metrics: "Metrics",
  roles: "Agents",
  domain: "State",
};

/**
 * 場所の名前（左の案内・タブ・パンくず・ページの題）は IT で定番の英語にし、中身（説明・表・ボタン）は日本語のまま
 * にする（#393、ADR 0065、docs/design/ui.md 5 節）。名前はこのファイルの定数にだけ書く（英語版 #394 の下ごしらえ）。
 */

/** 左の案内の項目（チャット欄には、名前ではなくこの ID を今いるページとして渡す） */
export type Section =
  | "home"
  | "books"
  | "platform"
  | "settings"
  | "status"
  | "traces"
  | "trace"
  | "guide"
  | "book"
  | "intake"
  | "docs"
  | "chapters"
  | "chapter"
  | "runs"
  | "run"
  | "outputs"
  | "scores"
  | "releases"
  | "changes"
  | "finish"
  | "revise"
  | "ledger"
  | "links"
  | "bookSettings";

/** 左の案内・パンくず・見出しで同じ名前を使う（ui.md 5 節） */
export const SECTION_LABELS: Record<
  Exclude<
    Section,
    "home" | "books" | "platform" | "settings" | "status" | "traces" | "trace" | "guide" | "book" | "run" | "chapter"
  >,
  string
> = {
  intake: "Requirements",
  docs: "Design docs",
  chapters: "Chapters",
  runs: "Runs",
  outputs: "Artifacts",
  scores: "Scores",
  releases: "Releases",
  changes: "Changelog",
  finish: "Polish",
  revise: "Revisions",
  ledger: "Decisions",
  links: "Visited links",
  bookSettings: "Settings",
};

/**
 * 基盤（#511、ADR 0099）。サーバーの 4 つの基盤（ADR 0091）と同じ分け方で、全体の案内・上の帯の Platforms・
 * 本の中の案内の区切り（押せない見出し）に使う。仕上げと修正はループの中の確かめなので Generation に入る
 */
export type Platform = "generation" | "evaluation" | "observability" | "delivery";
export const PLATFORMS: Platform[] = ["generation", "evaluation", "observability", "delivery"];
export const PLATFORM_LABELS: Record<Platform, string> = {
  generation: "Generation",
  evaluation: "Evaluation",
  observability: "Observability",
  delivery: "Delivery",
};

export function platformLink(platform: Platform) {
  switch (platform) {
    case "generation":
      return linkOptions({ to: "/generation" });
    case "evaluation":
      return linkOptions({ to: "/evaluation" });
    case "observability":
      return linkOptions({ to: "/observability" });
    case "delivery":
      return linkOptions({ to: "/delivery" });
  }
}

/** 全体の項目と、左の下の操作の名前 */
export const SHELL_LABELS = {
  home: "Console Home",
  books: "Books",
  status: "Status",
  traces: "Traces",
  settings: "Settings",
  platforms: "Platforms",
  guide: "User guide",
  allBooks: "All books",
  overview: "Overview",
  chat: "Chat",
  signOut: "Sign out",
  collapse: "Collapse",
  menu: "Menu",
} as const;

export function homeLink() {
  return linkOptions({ to: "/" });
}

export function booksLink() {
  return linkOptions({ to: "/books" });
}

export function settingsLink() {
  return linkOptions({ to: "/settings" });
}

/** ユーザーガイドのページ（page は使い方の中の場所から .md を除いたもの。hash は見出しの印） */
export function guideLink(page = "index", hash?: string) {
  if (page === "index") return linkOptions({ to: "/guide", hash });
  return linkOptions({ to: "/guide/$", params: { _splat: page }, hash });
}

// ---- 状態（全体の画面。待ちの種類で絞る。#379） -------------------------------------

export type StatusWait = "quota" | "person" | "assets";
export const STATUS_WAITS: StatusWait[] = ["quota", "person", "assets"];

/** 状態の絞り込み（URL の search） */
export interface StatusSearch {
  wait?: StatusWait;
}

export function parseStatusSearch(raw: Record<string, unknown>): StatusSearch {
  const wait = typeof raw.wait === "string" ? raw.wait : "";
  return (STATUS_WAITS as string[]).includes(wait) ? { wait: wait as StatusWait } : {};
}

export function statusLink(search: StatusSearch = {}) {
  return linkOptions({ to: "/status", search });
}

// ---- トレース（全体の画面。本で絞る。#349） ---------------------------------------

export type TraceResult = "passed" | "failed" | "running" | "stopped" | "error";
export const TRACE_RESULTS: TraceResult[] = ["passed", "failed", "running", "stopped", "error"];

/** トレースの一覧の絞り込み（URL の search。ブックマーク・共有できる） */
export interface TraceSearch {
  book?: string;
  chapter?: string;
  role?: string;
  result?: TraceResult;
  since?: string;
  until?: string;
}

const DAY = /^\d{4}-\d{2}-\d{2}$/;

/** URL の search を読む。知らない項目・形の合わない値・空の値は落とす */
export function parseTraceSearch(raw: Record<string, unknown>): TraceSearch {
  const text = (value: unknown) => (typeof value === "string" && value.trim() ? value.trim() : undefined);
  const search: TraceSearch = {};
  const book = text(raw.book);
  const chapter = text(raw.chapter);
  const role = text(raw.role);
  const result = text(raw.result);
  const since = text(raw.since);
  const until = text(raw.until);
  if (book) search.book = book;
  if (chapter) search.chapter = chapter;
  if (role) search.role = role;
  if (result && (TRACE_RESULTS as string[]).includes(result)) search.result = result as TraceResult;
  if (since && DAY.test(since)) search.since = since;
  if (until && DAY.test(until)) search.until = until;
  return search;
}

export function tracesLink(search: TraceSearch = {}) {
  return linkOptions({ to: "/traces", search });
}

export function traceLink(bookId: string, traceId: string) {
  return linkOptions({ to: "/traces/$traceId", params: { traceId }, search: { book: bookId } });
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

// ---- 変更の記録（#239） ----------------------------------------------------------

export interface ChangesSearch {
  /** 選んだ記録（commit） */
  version?: string;
}

// 記録の commit の書き方（domain/versioning.py の COMMIT_PATTERN と同じ。SHA-1 か SHA-256）
const COMMIT = /^(?:[0-9a-f]{40}|[0-9a-f]{64})$/;

export function parseChangesSearch(raw: Record<string, unknown>): ChangesSearch {
  return typeof raw.version === "string" && COMMIT.test(raw.version) ? { version: raw.version } : {};
}

export function changesLink(bookId: string, version?: string) {
  return linkOptions({ to: "/books/$bookId/changes", params: { bookId }, search: version ? { version } : {} });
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

export function scoresLink(bookId: string) {
  return linkOptions({ to: "/books/$bookId/scores", params: { bookId } });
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
    case "scores":
      return scoresLink(bookId);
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
    case "changes":
      return changesLink(bookId);
    case "bookSettings":
      return bookSettingsLink(bookId);
  }
}

/** ページへのリンク（Link に広げて渡す） */
export type PageLink =
  | ReturnType<typeof homeLink>
  | ReturnType<typeof booksLink>
  | ReturnType<typeof settingsLink>
  | ReturnType<typeof bookLink>
  | ReturnType<typeof statusLink>
  | ReturnType<typeof tracesLink>
  | ReturnType<typeof traceLink>
  | ReturnType<typeof guideLink>
  | ReturnType<typeof platformLink>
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
  /** 基盤のトップ（section が platform のとき） */
  platform?: Platform;
  /** トレース 1 つ（全体の画面）：絞っている本と、試行の名前 */
  traceBookId?: string;
  traceLabel?: string;
}

/** パンくず。本の一覧より下のページに出す。名前は左の案内と同じにする（ui.md 5 節） */
export function breadcrumbsFor(place: PlaceInBook): Crumb[] {
  const { section, bookId } = place;
  if (section === "traces") {
    // トレースは観測の基盤の中（#511）
    return [
      { label: PLATFORM_LABELS.observability, link: platformLink("observability") },
      { label: SHELL_LABELS.traces, current: true },
    ];
  }
  if (section === "trace") {
    // 全体の画面なので、本の一覧の下ではなく、観測の基盤のトレースの一覧の下
    return [
      { label: PLATFORM_LABELS.observability, link: platformLink("observability") },
      { label: SHELL_LABELS.traces, link: tracesLink(place.traceBookId ? { book: place.traceBookId } : {}) },
      { label: place.traceLabel ?? TAB_LABELS.trace, current: true },
    ];
  }
  if (
    section === "home" ||
    section === "books" ||
    section === "platform" ||
    section === "settings" ||
    section === "status" ||
    section === "guide" ||
    !bookId
  ) {
    return [];
  }
  const crumbs: Crumb[] = [
    { label: SHELL_LABELS.books, link: booksLink() },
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
