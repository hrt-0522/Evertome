import { QueryClient, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { EventMessage, EventType } from "./models";
import { useEvents } from "./useEvents";

/**
 * 取得と控え（TanStack Query。#352、ADR 0049）。
 *
 * 控えの鍵は資源の階層にそろえる（本の中の資源は ["book", 本, 資源, …]）。
 * 変化の知らせ（/api/v1/events）が来たら、その資源の控えだけを読み直す（keysForEvent）。
 * 知らせで読み直すので、時間で古くする必要はない（staleTime は無限。つながり直したら全部読み直す）。
 */

export const queryKeys = {
  server: () => ["server"] as const,
  session: () => ["session"] as const,
  agentLogin: () => ["agent-login"] as const,
  publishSettings: () => ["publish-settings"] as const,
  libraryLinks: () => ["links"] as const,
  books: () => ["books"] as const,
  /** 本をまたいだ状態（#379）。絞り込みごとに控え、知らせでは頭の ["status"] で全部読み直す */
  status: (wait?: string) => (wait ? (["status", wait] as const) : (["status"] as const)),
  job: (jobId: string) => ["job", jobId] as const,
  book: (bookId: string) => ["book", bookId, "summary"] as const,
  settings: (bookId: string) => ["book", bookId, "settings"] as const,
  intake: (bookId: string) => ["book", bookId, "intake"] as const,
  documents: (bookId: string) => ["book", bookId, "documents"] as const,
  finish: (bookId: string) => ["book", bookId, "finish"] as const,
  revisions: (bookId: string) => ["book", bookId, "revisions"] as const,
  ledger: (bookId: string) => ["book", bookId, "ledger"] as const,
  links: (bookId: string) => ["book", bookId, "links"] as const,
  chat: (bookId: string) => ["book", bookId, "chat"] as const,
  versions: (bookId: string) => ["book", bookId, "versions"] as const,
  backup: (bookId: string) => ["book", bookId, "versions", "backup"] as const,
  /** 記録 1 件で変わったもの（#239）。記録は変わらないので、知らせでは読み直さない（鍵を versions の外に置く） */
  versionChanges: (bookId: string, version: string) => ["book", bookId, "changes", version] as const,
  chapterDiff: (bookId: string, version: string, chapterId: string) =>
    ["book", bookId, "changes", version, chapterId] as const,
  delivery: (bookId: string) => ["book", bookId, "delivery"] as const,
  evaluations: (bookId: string) => ["book", bookId, "evaluations"] as const,
  chapters: (bookId: string) => ["book", bookId, "chapters"] as const,
  chapter: (bookId: string, chapterId: string) => ["book", bookId, "chapters", "detail", chapterId] as const,
  traces: (bookId: string) => ["book", bookId, "traces"] as const,
  /** 全部の本のトレース（#380）。本の知らせのたびに、本をまたいだ一覧も読み直す */
  libraryTraces: () => ["traces"] as const,
  /** 本と日ごとの費用（#541）。実行のスパンと仕事（チャット・要件定義）の記録から数える */
  usage: () => ["usage"] as const,
  trace: (bookId: string, traceId: string) => ["book", bookId, "traces", "detail", traceId] as const,
  runs: (bookId: string) => ["book", bookId, "runs"] as const,
  run: (bookId: string, runId: string) => ["book", bookId, "runs", runId] as const,
};

export type QueryKey = readonly unknown[];

/** 知らせの種類ごとに、読み直す控え（本のない知らせは、本の外の控えだけ） */
const BOOK_KEYS: Record<EventType, (bookId: string) => QueryKey[]> = {
  // 章の進み具合（write/progress.json）は本の知らせで変わる
  "book.updated": (bookId) => [
    queryKeys.books(),
    queryKeys.book(bookId),
    queryKeys.chapters(bookId),
    queryKeys.status(),
  ],
  "loop.changed": (bookId) => [queryKeys.books(), queryKeys.book(bookId), queryKeys.status()],
  "run.updated": (bookId) => [
    queryKeys.books(),
    queryKeys.runs(bookId),
    queryKeys.book(bookId),
    queryKeys.finish(bookId),
    queryKeys.documents(bookId),
    // 周の記録（write/rounds/）は実行が進むと増える
    queryKeys.chapters(bookId),
    queryKeys.traces(bookId),
    queryKeys.libraryTraces(),
    // 今のノード・利用枠の待ち（#379）
    queryKeys.status(),
  ],
  // 仕事の単位のトレースもスパンから作る（#349）
  "run.spans_appended": (bookId) => [
    queryKeys.runs(bookId),
    queryKeys.traces(bookId),
    queryKeys.libraryTraces(),
    queryKeys.usage(),
  ],
  // 仕事（要件定義のターン・チャットの返事）が進んだら、仕事の様子と、それを映す対話を読み直す
  "job.updated": (bookId) => [["job"], queryKeys.intake(bookId), queryKeys.chat(bookId), queryKeys.usage()],
  // あなたの番（要件定義の質問・変更）は本のまとめと状態に出る（#379）
  "intake.updated": (bookId) => [
    queryKeys.intake(bookId),
    queryKeys.book(bookId),
    queryKeys.books(),
    queryKeys.status(),
  ],
  "chat.updated": (bookId) => [queryKeys.chat(bookId)],
  "revisions.updated": (bookId) => [
    queryKeys.revisions(bookId),
    queryKeys.book(bookId),
    queryKeys.chapters(bookId),
    queryKeys.books(),
    queryKeys.status(),
  ],
  "ledger.updated": (bookId) => [queryKeys.ledger(bookId), queryKeys.book(bookId)],
  "versions.updated": (bookId) => [queryKeys.books(), queryKeys.versions(bookId), queryKeys.delivery(bookId)],
  "notification.created": (bookId) => [queryKeys.book(bookId)],
  "server.updated": () => [queryKeys.server(), queryKeys.agentLogin()],
};

const LIBRARY_KEYS: Partial<Record<EventType, QueryKey[]>> = {
  "book.updated": [queryKeys.books(), queryKeys.status()],
  "loop.changed": [queryKeys.books(), queryKeys.status()],
  "job.updated": [["job"]],
  "server.updated": [queryKeys.server(), queryKeys.agentLogin()],
};

export function keysForEvent(event: EventMessage): QueryKey[] {
  // サーバーは初めて見た本の印を覚えるだけで、それまでの変化（仕事の終わり・修正項目など）を
  // 個別には知らせない。なので、その本の控えを全部と、待っている仕事を読み直す（#467）
  if (event.book_id && event.type === "book.updated" && event.data.created)
    return [["book", event.book_id], ["job"], queryKeys.books(), queryKeys.status()];
  if (event.book_id) return BOOK_KEYS[event.type](event.book_id);
  return LIBRARY_KEYS[event.type] ?? [];
}

const ALL_TYPES = Object.keys(BOOK_KEYS) as EventType[];

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: Number.POSITIVE_INFINITY,
        retry: 1,
        refetchOnWindowFocus: false,
      },
    },
  });
}

/** 続けて来た知らせをまとめる間（ループが書いている間は、同じファイルが何度も変わる） */
export const EVENT_BATCH_MILLISECONDS = 300;

/**
 * 続けて来た知らせの読み直しを、delayMs の間まとめて、同じ控えは 1 回にする。
 * flush で今までの分をすぐ捨てる（全部を読み直すとき）。
 */
export function createInvalidationBatcher(
  invalidate: (queryKey: QueryKey) => void,
  delayMs = EVENT_BATCH_MILLISECONDS,
) {
  const pending = new Map<string, QueryKey>();
  let timer: ReturnType<typeof setTimeout> | null = null;
  return {
    add(keys: QueryKey[]) {
      for (const queryKey of keys) pending.set(JSON.stringify(queryKey), queryKey);
      if (timer) return;
      timer = setTimeout(() => {
        timer = null;
        const keys = [...pending.values()];
        pending.clear();
        for (const queryKey of keys) invalidate(queryKey);
      }, delayMs);
    },
    clear() {
      if (timer) clearTimeout(timer);
      timer = null;
      pending.clear();
    },
  };
}

/**
 * 画面全体で 1 回だけ置く：知らせが来たら、その資源の控えを読み直す（続けて来た知らせはまとめる）。
 * resync（サーバーが覚えていない範囲からのつなぎ直し）なら、全部を読み直す。
 */
export function useInvalidateOnEvents() {
  const queryClient = useQueryClient();
  const [batcher] = useState(() =>
    createInvalidationBatcher((queryKey) => void queryClient.invalidateQueries({ queryKey })),
  );
  useEffect(() => () => batcher.clear(), [batcher]);
  useEvents({ types: ALL_TYPES }, (event) => {
    if (event === null) {
      batcher.clear();
      void queryClient.invalidateQueries();
      return;
    }
    batcher.add(keysForEvent(event));
  });
}
