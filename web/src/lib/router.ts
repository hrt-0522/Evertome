import { useEffect, useState } from "react";

export type Tab = "overview" | "trace" | "metrics" | "roles" | "domain";
export const TABS: Tab[] = ["overview", "trace", "metrics", "roles", "domain"];

/**
 * 画面の場所（URL の # のあと）。どれもブックマークできる。
 *   #/                         本の一覧
 *   #/books/<本>                    本のトップ（状態と Start・Stop）
 *   #/books/<本>/intake             要件定義
 *   #/books/<本>/docs/<文書>        設計書
 *   #/books/<本>/outputs            成果物（本の HTML・PDF・書き出し）
 *   #/books/<本>/finish             仕上げ（報告と、仕上げエージェントが直した差分）
 *   #/books/<本>/revise             修正（修正項目の一覧）
 *   #/books/<本>/ledger             決めごと台帳（決定の一覧と、値の差し替え）
 *   #/books/<本>/links              参照したリンク（エージェントが見に行った URL と結果。#168）
 *   #/books/<本>/runs               実行の一覧
 *   #/books/<本>/runs/<実行>/<タブ>  実行の中身
 */
export type Route =
  | { page: "books" }
  | { page: "book"; bookId: string }
  | { page: "intake"; bookId: string }
  | { page: "docs"; bookId: string; docId: string | null }
  | { page: "runs"; bookId: string }
  | { page: "outputs"; bookId: string }
  | { page: "finish"; bookId: string }
  | { page: "revise"; bookId: string }
  | { page: "ledger"; bookId: string }
  | { page: "links"; bookId: string }
  | { page: "run"; bookId: string; runId: string; tab: Tab };

export function parseHash(hash: string): Route {
  const parts = hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  if (parts[0] !== "books" || !parts[1]) return { page: "books" };
  const bookId = parts[1];
  if (parts[2] === "intake") return { page: "intake", bookId };
  if (parts[2] === "docs") return { page: "docs", bookId, docId: parts[3] ?? null };
  if (parts[2] === "runs" && parts[3]) {
    const tab = (TABS as string[]).includes(parts[4] ?? "") ? (parts[4] as Tab) : "overview";
    return { page: "run", bookId, runId: parts[3], tab };
  }
  if (parts[2] === "runs") return { page: "runs", bookId };
  if (parts[2] === "outputs") return { page: "outputs", bookId };
  if (parts[2] === "finish") return { page: "finish", bookId };
  if (parts[2] === "revise") return { page: "revise", bookId };
  if (parts[2] === "ledger") return { page: "ledger", bookId };
  if (parts[2] === "links") return { page: "links", bookId };
  return { page: "book", bookId };
}

const enc = encodeURIComponent;

export function bookHref(
  bookId: string,
  view: "" | "intake" | "runs" | "outputs" | "finish" | "revise" | "ledger" | "links" = "",
): string {
  return `#/books/${enc(bookId)}${view ? `/${view}` : ""}`;
}

/** 書き出した本（site/）のページ。API が本のフォルダから出す。 */
export function siteHref(bookId: string, path = "index.html"): string {
  return `/api/v1/books/${encodeURIComponent(bookId)}/site/${path}`;
}

export function docsHref(bookId: string, docId?: string): string {
  return `#/books/${enc(bookId)}/docs${docId ? `/${enc(docId)}` : ""}`;
}

export function runHref(bookId: string, runId: string, tab: Tab = "overview"): string {
  return `#/books/${enc(bookId)}/runs/${enc(runId)}/${tab}`;
}

export function useRoute(): Route {
  const [route, setRoute] = useState(() => parseHash(window.location.hash));
  useEffect(() => {
    const onChange = () => setRoute(parseHash(window.location.hash));
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}
