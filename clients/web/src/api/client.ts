import { i18n } from "../i18n";
import { ApiError, http, unwrap } from "./http";
import type {
  LedgerEntry,
  PublishSettingsUpdate,
  PublishTarget,
  RequirementsDocument,
  RevisionItem,
  RevisionKind,
  HumanRevisionStatus,
  BookSettingsUpdate,
  IntakeAnswers,
  ChatMessage,
  ChapterQuery,
  StatusQuery,
  TraceQuery,
} from "./models";

/**
 * 画面が使う API の操作。呼び出しは openapi-fetch で型付き（http.ts）。答えの型は schema.d.ts で決まり、
 * ここでは書かない（#352）。一覧を続けて読む・読み直した形を返すなど、画面が組み立てるものだけをここに置く。
 * 読むものは queries.ts の鍵で TanStack Query に控え、知らせで読み直す（hooks.ts）。
 */

const book = (bookId: string) => ({ params: { path: { book_id: bookId } } });

/** 区切って返る一覧を、next_cursor がなくなるまで続けて読む。数などの一覧全体の値は最後のページのもの */
async function readAllPages<Page extends { items: unknown[]; next_cursor: string | null }>(
  readPage: (cursor: string | null) => Promise<Page>,
): Promise<Page> {
  const items: Page["items"][number][] = [];
  let cursor: string | null = null;
  let page: Page;
  do {
    page = await readPage(cursor);
    items.push(...page.items);
    cursor = page.next_cursor;
  } while (cursor);
  return { ...page, items, next_cursor: null };
}

const PAGE = 200;

async function allBooks() {
  const page = await readAllPages((cursor) =>
    unwrap(http.GET("/api/v1/books", { params: { query: { limit: PAGE, cursor: cursor ?? undefined } } })),
  );
  return page.items;
}

/** 修正の画面の形：全部の修正項目と数・選べるページ、自動で直すか（本の設定） */
async function revisionsState(bookId: string) {
  const [page, settings] = await Promise.all([
    readAllPages((cursor) =>
      unwrap(
        http.GET("/api/v1/books/{book_id}/revisions", {
          params: { path: { book_id: bookId }, query: { limit: PAGE, cursor: cursor ?? undefined } },
        }),
      ),
    ),
    unwrap(http.GET("/api/v1/books/{book_id}/settings", book(bookId))),
  ]);
  return { items: page.items, counts: page.counts, pages: page.pages, auto_revise: settings.auto_revise };
}
export type RevisionsState = Awaited<ReturnType<typeof revisionsState>>;

/** 修正項目を直す（中身と状態）。item は画面が読んだときの項目（etag で、ほかで直されていないかを確かめる） */
async function updateRevision(
  bookId: string,
  item: RevisionItem,
  changes: { status?: HumanRevisionStatus; pages?: string[]; location?: string; request?: string },
): Promise<RevisionsState> {
  await unwrap(
    http.PATCH("/api/v1/books/{book_id}/revisions/{item_id}", {
      params: { path: { book_id: bookId, item_id: item.id }, header: { "If-Match": item.etag } },
      body: changes,
    }),
  );
  return revisionsState(bookId);
}

/** 台帳の画面の形：全部の決めごとと数 */
async function ledgerState(bookId: string) {
  const page = await readAllPages((cursor) =>
    unwrap(
      http.GET("/api/v1/books/{book_id}/ledger/entries", {
        params: { path: { book_id: bookId }, query: { limit: PAGE, cursor: cursor ?? undefined } },
      }),
    ),
  );
  return { entries: page.items, counts: page.counts };
}
export type LedgerState = Awaited<ReturnType<typeof ledgerState>>;

const entryPath = (bookId: string, entry: LedgerEntry) => ({
  params: { path: { book_id: bookId, entry_id: entry.id }, header: { "If-Match": entry.etag } },
});

/** 実行の一覧を全部読む（新しく始めた順） */
async function allRuns(bookId: string) {
  const page = await readAllPages((cursor) =>
    unwrap(
      http.GET("/api/v1/books/{book_id}/runs", {
        params: { path: { book_id: bookId }, query: { limit: PAGE, cursor: cursor ?? undefined } },
      }),
    ),
  );
  return page.items;
}

/** スパンを from（前に返した cursor。なければ最初）から全部読み、続きを読む位置と一緒に返す */
async function allSpans(bookId: string, runId: string, from = "") {
  const spans = [];
  let cursor = from;
  for (;;) {
    const page = await unwrap(
      http.GET("/api/v1/books/{book_id}/runs/{run_id}/spans", {
        params: { path: { book_id: bookId, run_id: runId }, query: { limit: 5000, cursor: cursor || undefined } },
      }),
    );
    spans.push(...page.items);
    cursor = page.next_cursor;
    if (!page.has_more) return { spans, cursor };
  }
}

/** 本の設定を直す。etag は画面が読んだときの印（ほかで直されていたら 412 で断られる）。
 *  etag がなければ、今の設定を読んでから直す（トグルのように、値を丸ごと決める操作だけで使う）。 */
async function updateSettings(bookId: string, changes: BookSettingsUpdate, etag?: string) {
  const current = etag ?? (await unwrap(http.GET("/api/v1/books/{book_id}/settings", book(bookId)))).etag;
  return unwrap(
    http.PATCH("/api/v1/books/{book_id}/settings", {
      params: { path: { book_id: bookId }, header: { "If-Match": current } },
      body: changes,
    }),
  );
}

/** 修正項目を足すときの中身。kind が rewrite なら、pages は章 1 つ。 */
export interface NewRevision {
  kind: RevisionKind;
  pages: string[];
  location: string;
  problem: string;
  request: string;
}

export const api = {
  health: () => unwrap(http.GET("/api/v1/server")),
  books: allBooks,
  book: (bookId: string) => unwrap(http.GET("/api/v1/books/{book_id}", book(bookId))),
  /** 新しい本。slug（公開用の名前）があれば、控えのリポジトリ book-<slug> も作る（#100）。 */
  createBook: (body: { name: string; slug?: string; simulate?: boolean; sources?: BookSettingsUpdate["sources"] }) =>
    unwrap(http.POST("/api/v1/books", { body })),
  /** 本のフォルダを books/.trash/ に移す（消さない）。動いている本は断られる。 */
  deleteBook: (bookId: string) => unwrap(http.DELETE("/api/v1/books/{book_id}", book(bookId))),
  start: (bookId: string, fresh = false) =>
    unwrap(http.POST("/api/v1/books/{book_id}/loop:start", { ...book(bookId), body: { fresh } })),
  stop: (bookId: string) => unwrap(http.POST("/api/v1/books/{book_id}/loop:stop", book(bookId))),
  restart: (bookId: string) => unwrap(http.POST("/api/v1/books/{book_id}/loop:restart", book(bookId))),

  /** 計画の文書。見出しと決まった文は language で（本の中身は本の言語のまま。#460） */
  documents: async (bookId: string, language: "ja" | "en" = "ja") =>
    (
      await unwrap(
        http.GET("/api/v1/books/{book_id}/documents", {
          params: { path: { book_id: bookId }, query: { lang: language } },
        }),
      )
    ).items,
  intake: (bookId: string) => unwrap(http.GET("/api/v1/books/{book_id}/intake", book(bookId))),
  /** 人の番を送る。エージェントのターンは仕事（job）として裏で動く（#149） */
  answer: (bookId: string, answers: IntakeAnswers, text: string) =>
    unwrap(http.POST("/api/v1/books/{book_id}/intake/turns", { ...book(bookId), body: { answers, text } })),
  /** 下書きを直す。etag は読んだときの draft_etag（ほかで書き換わっていれば 412） */
  editDraft: (bookId: string, draft: RequirementsDocument, etag: string) =>
    unwrap(
      http.PUT("/api/v1/books/{book_id}/intake/draft", {
        params: { path: { book_id: bookId }, header: { "If-Match": etag } },
        body: draft,
      }),
    ),
  /** 読んだときの下書き（etag）のまま、要件書の新しいバージョンを確定する */
  commit: (bookId: string, etag: string) =>
    unwrap(
      http.POST("/api/v1/books/{book_id}/intake:commit", {
        params: { path: { book_id: bookId }, header: { "If-Match": etag } },
      }),
    ),
  /** ファイルの中身をそのまま送る（multipart にしない） */
  placeResource: (bookId: string, file: File) =>
    unwrap(
      http.PUT("/api/v1/books/{book_id}/intake/resources/{name}", {
        params: { path: { book_id: bookId, name: file.name } },
        body: file as unknown as string,
        bodySerializer: (body) => body as unknown as Blob,
        headers: { "Content-Type": "application/octet-stream" },
      }),
    ),
  removeResource: (bookId: string, name: string) =>
    unwrap(
      http.DELETE("/api/v1/books/{book_id}/intake/resources/{name}", {
        params: { path: { book_id: bookId, name } },
      }),
    ),
  assessChange: (bookId: string) => unwrap(http.POST("/api/v1/books/{book_id}/intake/change:assess", book(bookId))),
  /** 仕事（長い処理）の様子（#149） */
  job: (jobId: string) => unwrap(http.GET("/api/v1/jobs/{job_id}", { params: { path: { job_id: jobId } } })),
  cancelJob: (jobId: string) =>
    unwrap(http.POST("/api/v1/jobs/{job_id}:cancel", { params: { path: { job_id: jobId } } })),
  decideChange: (bookId: string, decision: "partial" | "whole") =>
    unwrap(http.POST("/api/v1/books/{book_id}/intake/change:decide", { ...book(bookId), body: { decision } })),

  finish: (bookId: string) => unwrap(http.GET("/api/v1/books/{book_id}/finish", book(bookId))),

  revisions: revisionsState,
  addRevision: async (bookId: string, body: NewRevision) => {
    await unwrap(http.POST("/api/v1/books/{book_id}/revisions", { ...book(bookId), body }));
    return revisionsState(bookId);
  },
  setRevisionStatus: (bookId: string, item: RevisionItem, status: HumanRevisionStatus) =>
    updateRevision(bookId, item, { status }),
  editRevision: (bookId: string, item: RevisionItem, body: { pages?: string[]; location?: string; request?: string }) =>
    updateRevision(bookId, item, body),
  /** 画面に出す名前を変える。etag は本を読んだときの印（summary.etag） */
  renameBook: (bookId: string, name: string, etag: string) =>
    unwrap(
      http.PATCH("/api/v1/books/{book_id}", {
        params: { path: { book_id: bookId }, header: { "If-Match": etag } },
        body: { name },
      }),
    ),
  /** 本の ID を移す。etag は読んだときの本の印（ほかで直されていれば 412） */
  changeBookId: (bookId: string, newId: string, etag: string) =>
    unwrap(
      http.POST("/api/v1/books/{book_id}:change-id", {
        params: { path: { book_id: bookId }, header: { "If-Match": etag } },
        body: { new_id: newId },
      }),
    ),
  bookSettings: (bookId: string) => unwrap(http.GET("/api/v1/books/{book_id}/settings", book(bookId))),
  updateSettings,
  loginStatus: () => unwrap(http.GET("/api/v1/agent-login")),
  saveLoginToken: (token: string) => unwrap(http.PUT("/api/v1/agent-login", { body: { token } })),
  clearLoginToken: () => unwrap(http.DELETE("/api/v1/agent-login")),
  verifyLogin: () => unwrap(http.POST("/api/v1/agent-login:verify")),
  publishSettings: () => unwrap(http.GET("/api/v1/publish-settings")),
  /** 公開の設定を置き換える。etag は読んだときの印（ほかで変えられていたら 412 で断られる） */
  savePublishSettings: (settings: PublishSettingsUpdate, etag: string) =>
    unwrap(http.PUT("/api/v1/publish-settings", { params: { header: { "If-Match": etag } }, body: settings })),
  /** テスト公開・公開の仕事を始める（202。結果は仕事の summary と deployments で読む。#269） */
  publish: (bookId: string, target: PublishTarget) =>
    unwrap(http.POST("/api/v1/books/{book_id}:publish", { ...book(bookId), body: { target } })),
  /** 公開の先ごとに今出ているものと、戻せるリリース、配布の記録（#319） */
  deployments: (bookId: string) => unwrap(http.GET("/api/v1/books/{book_id}/deployments", book(bookId))),
  publishConditions: (bookId: string) => unwrap(http.GET("/api/v1/books/{book_id}/publish-conditions", book(bookId))),
  evaluations: (bookId: string) => unwrap(http.GET("/api/v1/books/{book_id}/evaluations", book(bookId))),
  /** 本と日ごとの費用（#534）。画面の時差で日を区切る（#541） */
  dailyUsage: (query: { until: string; days: number; utc_offset_minutes: number }) =>
    unwrap(http.GET("/api/v1/usage/daily", { params: { query } })),
  /** 採点の推移（#506）。評価の基盤のトップが本ごとに読む */
  scoreTrend: (bookId: string) => unwrap(http.GET("/api/v1/books/{book_id}/evaluations/trend", book(bookId))),
  evaluate: (bookId: string, target: PublishTarget) =>
    unwrap(http.POST("/api/v1/books/{book_id}:evaluate", { ...book(bookId), body: { target } })),
  evaluateWithLlm: (bookId: string, target: PublishTarget) =>
    unwrap(http.POST("/api/v1/books/{book_id}:evaluate-with-llm", { ...book(bookId), body: { target } })),
  /** 前にその公開の先に出したリリースを、作り直さずにもう一度出す仕事を始める（#319・#269） */
  rollback: (bookId: string, target: PublishTarget, releaseId: string) =>
    unwrap(http.POST("/api/v1/books/{book_id}:rollback", { ...book(bookId), body: { target, release_id: releaseId } })),
  /** 章の一覧（設計書の並び順。#359）。cursor は前のページの next_cursor */
  chapters: (bookId: string, filter: ChapterQuery, cursor?: string) =>
    unwrap(
      http.GET("/api/v1/books/{book_id}/chapters", {
        params: { path: { book_id: bookId }, query: { ...filter, cursor } },
      }),
    ),
  chapter: (bookId: string, chapterId: string) =>
    unwrap(
      http.GET("/api/v1/books/{book_id}/chapters/{chapter_id}", {
        params: { path: { book_id: bookId, chapter_id: chapterId } },
      }),
    ),
  /** 全部の本の状態。待ちの種類で絞れる（#379） */
  status: (filter: StatusQuery) => unwrap(http.GET("/api/v1/status", { params: { query: filter } })),
  /** 全部の本の仕事の単位。新しい順（#380） */
  libraryTraces: (filter: TraceQuery, cursor?: string) =>
    unwrap(http.GET("/api/v1/traces", { params: { query: { ...filter, cursor } } })),
  /** 仕事の単位（章の 1 試行など）の一覧。新しい順（#349） */
  traces: (bookId: string, filter: TraceQuery, cursor?: string) =>
    unwrap(
      http.GET("/api/v1/books/{book_id}/traces", {
        params: { path: { book_id: bookId }, query: { ...filter, cursor } },
      }),
    ),
  trace: (bookId: string, traceId: string) =>
    unwrap(
      http.GET("/api/v1/books/{book_id}/traces/{trace_id}", {
        params: { path: { book_id: bookId, trace_id: traceId } },
      }),
    ),
  /** バージョンの記録（新しい順）。cursor は前のページの next_cursor */
  versions: (bookId: string, cursor?: string) =>
    unwrap(http.GET("/api/v1/books/{book_id}/versions", { params: { path: { book_id: bookId }, query: { cursor } } })),
  versionChanges: (bookId: string, version: string) =>
    unwrap(
      http.GET("/api/v1/books/{book_id}/versions/{book_version}/changes", {
        params: { path: { book_id: bookId, book_version: version } },
      }),
    ),
  chapterDiff: (bookId: string, version: string, chapterId: string) =>
    unwrap(
      http.GET("/api/v1/books/{book_id}/versions/{book_version}/chapters/{chapter_id}/diff", {
        params: { path: { book_id: bookId, book_version: version, chapter_id: chapterId } },
      }),
    ),
  backup: (bookId: string) => unwrap(http.GET("/api/v1/books/{book_id}/backup", book(bookId))),
  /** 控えの先を決めてすぐ送る。etag は控えを読んだときの印 */
  setBackupRemote: (bookId: string, remoteUrl: string, etag: string) =>
    unwrap(
      http.PUT("/api/v1/books/{book_id}/backup", {
        params: { path: { book_id: bookId }, header: { "If-Match": etag } },
        body: { remote_url: remoteUrl },
      }),
    ),
  /** まだ送っていない記録を控えに送る仕事を始める（202。#269） */
  pushBackup: (bookId: string) => unwrap(http.POST("/api/v1/books/{book_id}/backup:push", book(bookId))),
  /** GitHub に book-<公開用の名前> の非公開リポジトリを作り、控えの先にして送る仕事を始める（#100・#269）。 */
  createBackupRepository: (bookId: string, etag: string) =>
    unwrap(
      http.POST("/api/v1/books/{book_id}/backup:create-repository", {
        params: { path: { book_id: bookId }, header: { "If-Match": etag } },
      }),
    ),
  chat: (bookId: string) => unwrap(http.GET("/api/v1/books/{book_id}/chat", book(bookId))),
  /**
   * 発言（または聞き返しへの答え）を送る。答えはエージェントが仕事として裏で考える（202。#269）ので、
   * 考えている途中の chat を返す。終わりは仕事の知らせで chat を読み直して見る（queries.ts）
   */
  sendChat: async (bookId: string, body: ChatMessage) => {
    await unwrap(http.POST("/api/v1/books/{book_id}/chat/messages", { ...book(bookId), body }));
    return unwrap(http.GET("/api/v1/books/{book_id}/chat", book(bookId)));
  },
  acceptChatProposal: (bookId: string, proposalId: string) =>
    unwrap(
      http.POST("/api/v1/books/{book_id}/chat/proposals/{proposal_id}:accept", {
        params: { path: { book_id: bookId, proposal_id: proposalId } },
      }),
    ),
  ledger: ledgerState,
  links: (bookId: string) => unwrap(http.GET("/api/v1/books/{book_id}/links", book(bookId))),
  libraryLinks: () => unwrap(http.GET("/api/v1/links")),
  approveLedgerEntry: async (bookId: string, entry: LedgerEntry, replace = false) => {
    const result = await unwrap(
      http.POST("/api/v1/books/{book_id}/ledger/entries/{entry_id}:approve", {
        ...entryPath(bookId, entry),
        body: { replace },
      }),
    );
    return { ...result, ...(await ledgerState(bookId)) };
  },
  approveAllLedgerEntries: async (bookId: string) => {
    const result = await unwrap(http.POST("/api/v1/books/{book_id}/ledger:approve-all", book(bookId)));
    return { ...result, ...(await ledgerState(bookId)) };
  },
  /** 候補を振り分け直す仕事を始める（202。報告は仕事の summary に出る。#269） */
  triageLedger: (bookId: string) => unwrap(http.POST("/api/v1/books/{book_id}/ledger:triage", book(bookId))),
  rejectLedgerEntry: async (bookId: string, entry: LedgerEntry) => {
    await unwrap(http.POST("/api/v1/books/{book_id}/ledger/entries/{entry_id}:reject", entryPath(bookId, entry)));
    return ledgerState(bookId);
  },
  replaceLedgerValue: async (bookId: string, entry: LedgerEntry, body: { value: string; avoid?: string[] }) => {
    const result = await unwrap(
      http.POST("/api/v1/books/{book_id}/ledger/entries/{entry_id}:replace-value", {
        ...entryPath(bookId, entry),
        body,
      }),
    );
    return { ...result, ...(await ledgerState(bookId)) };
  },
  editLedgerEntry: async (
    bookId: string,
    entry: LedgerEntry,
    body: { subject?: string; value?: string; avoid?: string[] },
  ) => {
    await unwrap(
      http.PATCH("/api/v1/books/{book_id}/ledger/entries/{entry_id}", { ...entryPath(bookId, entry), body }),
    );
    return ledgerState(bookId);
  },
  /** 機械の検査の誤りを、採用の修正項目として足す仕事を始める（202。足した数は仕事の summary。#269） */
  importCheckRevisions: (bookId: string) =>
    unwrap(http.POST("/api/v1/books/{book_id}/revisions:import-checks", book(bookId))),

  runs: allRuns,
  detail: (bookId: string, runId: string) =>
    unwrap(http.GET("/api/v1/books/{book_id}/runs/{run_id}", { params: { path: { book_id: bookId, run_id: runId } } })),
  spans: allSpans,
  metrics: (bookId: string, runId: string) =>
    unwrap(
      http.GET("/api/v1/books/{book_id}/runs/{run_id}/metrics", {
        params: { path: { book_id: bookId, run_id: runId } },
      }),
    ),
  sessionLog: async (bookId: string, runId: string, logName: string, tail = 200) =>
    (
      await unwrap(
        http.GET("/api/v1/books/{book_id}/runs/{run_id}/sessions/{log_name}", {
          params: { path: { book_id: bookId, run_id: runId, log_name: logName }, query: { tail } },
        }),
      )
    ).entries,
  /** 画面のログイン（クッキー）の終わりと中身。外からのログインは ID 提供元（#283） */
  session: () => unwrap(http.GET("/api/v1/session")),
  /** 変化のイベント。after より後（なければ、今のいちばん新しい番号だけ） */
  // 同じ道は、Accept で流れ（SSE）も返す。ここで読むのは JSON の答えだけ（流れは EventSource で読む）
  events: async (after?: number) => {
    const value = await unwrap(
      http.GET("/api/v1/events", { params: { query: { after: after === undefined ? undefined : String(after) } } }),
    );
    if (typeof value === "string") throw new ApiError(0, "unexpected_stream", i18n.t("api.streamNotJson"));
    return value;
  },
  /** 変化のイベントを流し続ける口（SSE）。after より後から */
  eventStreamUrl: (after: number) => `/api/v1/events?after=${after}`,
};

export type LedgerBulkResult = Awaited<ReturnType<typeof api.approveAllLedgerEntries>>;
export type LedgerReplaceResult = Awaited<ReturnType<typeof api.replaceLedgerValue>>;
export type NewBookSummary = Awaited<ReturnType<typeof api.createBook>>;
