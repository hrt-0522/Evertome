import type { components } from "./schema";
import type {
  BookIdChange,
  Deployments,
  PublishConditions,
  Evaluations,
  PublishedEvaluation,
  SessionInfo,
  BookPage,
  BookSettings,
  BookSettingsUpdate,
  BookTrashed,
  DomainDocument,
  EventPage,
  ChangeDecided,
  CommittedRequirements,
  IntakeAnswers,
  IntakeState,
  JobInfo,
  RequirementsDocument,
  Metrics,
  BookStatus,
  BookSummary,
  NewBookSummary,
  RunDetail,
  FinishInfo,
  ChatState,
  LedgerBulkResult,
  LedgerEntry,
  LedgerEntryPage,
  LedgerReplaceResult,
  LedgerState,
  LinksState,
  LoginStatus,
  RevisionItem,
  BackupStatus,
  RevisionKind,
  RevisionPage,
  RevisionsState,
  RevisionStatus,
  PublishResult,
  PublishSettings,
  PublishSettingsUpdate,
  PublishTarget,
  PlanDocuments,
  RunListItem,
  RunPage,
  SessionLog,
  Span,
  SpanPage,
  VersionPage,
} from "./types";

// ---- ログイン（画面のクッキー。#151） ----------------------------------------------------
// 画面は鍵の入ったクッキー（HttpOnly）で API を呼ぶ。クッキーがない・切れたとき（401）は、
// まず「この Mac の上の画面」としてクッキーを受け取りに行き（POST /session:local）、
// 外から開いていて受け取れなければ、鍵を入れる画面を出す（onUnauthenticated）。

let sessionPromise: Promise<boolean> | null = null;
const unauthenticatedListeners = new Set<() => void>();

/** 鍵を入れる画面を出すための知らせを受け取る。 */
export function onUnauthenticated(listener: () => void): () => void {
  unauthenticatedListeners.add(listener);
  return () => unauthenticatedListeners.delete(listener);
}

/** この Mac の上の画面なら、鍵なしでクッキーを受け取る。受け取れたら true。 */
function ensureSession(): Promise<boolean> {
  if (!sessionPromise) {
    sessionPromise = fetch("/api/v1/session:local", { method: "POST" })
      .then((response) => response.ok)
      .catch(() => false)
      .then((ok) => {
        if (!ok) unauthenticatedListeners.forEach((listener) => listener());
        // 次に 401 が来たら、もう一度試す（鍵を取り消された、期限が切れたなど）
        window.setTimeout(() => (sessionPromise = null), 1000);
        return ok;
      });
  }
  return sessionPromise;
}

/** 401 なら、クッキーを受け取ってから 1 回だけ送り直す（断られた要求は何もしていない）。 */
async function withSession(request: () => Promise<Response>): Promise<Response> {
  const response = await request();
  if (response.status !== 401) return response;
  return (await ensureSession()) ? request() : response;
}

async function readError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
  } catch {
    /* 本文が JSON でないとき */
  }
  return `${response.status} ${response.statusText}`;
}

async function getJson<T>(path: string): Promise<T> {
  const response = await withSession(() => fetch(path));
  if (!response.ok) throw new Error(await readError(response));
  return (await response.json()) as T;
}

/** 操作を送る。クッキーがなければ受け取ってから 1 回だけ送り直す。 */
async function send<T>(
  method: "POST" | "PUT" | "PATCH" | "DELETE",
  path: string,
  body?: unknown,
  extraHeaders: Record<string, string> = {},
): Promise<T> {
  const response = await withSession(() =>
    fetch(path, {
      method,
      headers: { "Content-Type": "application/json", ...extraHeaders },
      body: body === undefined ? undefined : JSON.stringify(body),
    }),
  );
  if (!response.ok) throw new Error(await readError(response));
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

/** ファイルの中身をそのまま送る（multipart にしない）。名前は path の ?name= に入れる。 */
async function sendFile<T>(path: string, file: Blob): Promise<T> {
  const response = await withSession(() =>
    fetch(path, {
      method: "PUT",
      headers: { "Content-Type": "application/octet-stream" },
      body: file,
    }),
  );
  if (!response.ok) throw new Error(await readError(response));
  return (await response.json()) as T;
}

const enc = encodeURIComponent;
const bookBase = (bookId: string) => `/api/v1/books/${enc(bookId)}`;

/** サーバーの様子（GET /server）。code_outdated：道具を更新したあと、サーバーが古いコードのまま動いているか */
export type ServerHealth = components["schemas"]["ServerInfo"];

/** 本の一覧を全部読む（一覧は区切って返るので、next_cursor がなくなるまで続けて読む） */
async function allBooks(): Promise<BookSummary[]> {
  const books: BookSummary[] = [];
  let cursor: string | null = null;
  do {
    const query: string = cursor ? `?limit=200&cursor=${enc(cursor)}` : "?limit=200";
    const page: BookPage = await getJson<BookPage>(`/api/v1/books${query}`);
    books.push(...(page.items as BookSummary[]));
    cursor = page.next_cursor;
  } while (cursor);
  return books;
}

/** 区切って返る一覧を、next_cursor がなくなるまで続けて読む。
 *  数などの一覧全体の値は、最後のページのものを使う。 */
async function readAllPages<Page extends { items: unknown[]; next_cursor: string | null }>(
  path: string,
): Promise<Page> {
  const items: unknown[] = [];
  let cursor: string | null = null;
  let page: Page;
  do {
    const query: string = cursor ? `?limit=200&cursor=${enc(cursor)}` : "?limit=200";
    page = await getJson<Page>(`${path}${query}`);
    items.push(...page.items);
    cursor = page.next_cursor;
  } while (cursor);
  return { ...page, items, next_cursor: null };
}

/** 修正の画面の形：全部の修正項目と数・選べるページ、自動で直すか（本の設定） */
async function revisionsState(bookId: string): Promise<RevisionsState> {
  const [page, settings] = await Promise.all([
    readAllPages<RevisionPage>(`${bookBase(bookId)}/revisions`),
    getJson<BookSettings>(`${bookBase(bookId)}/settings`),
  ]);
  return { items: page.items, counts: page.counts, pages: page.pages, auto_revise: settings.auto_revise };
}

/** 修正項目を直す（中身と状態）。item は画面が読んだときの項目（etag で、ほかで直されていないかを確かめる）。
 *  答えは、直したあとの修正の画面の形。 */
async function updateRevision(
  bookId: string,
  item: RevisionItem,
  changes: { status?: RevisionStatus; pages?: string[]; location?: string; request?: string },
): Promise<RevisionsState> {
  await send<RevisionItem>("PATCH", `${bookBase(bookId)}/revisions/${enc(item.id)}`, changes, {
    "If-Match": item.etag,
  });
  return revisionsState(bookId);
}

/** 台帳の画面の形：全部の決めごとと数 */
async function ledgerState(bookId: string): Promise<LedgerState> {
  const page = await readAllPages<LedgerEntryPage>(`${bookBase(bookId)}/ledger/entries`);
  return { entries: page.items, counts: page.counts };
}

const ledgerEntryPath = (bookId: string, entry: LedgerEntry) => `${bookBase(bookId)}/ledger/entries/${enc(entry.id)}`;

/** 決めごとを 1 つ変えて、変えたあとの台帳を返す。entry は画面が読んだときの決めごと（etag を If-Match に入れる）。 */
async function changeLedgerEntry<Result extends object>(
  bookId: string,
  entry: LedgerEntry,
  method: "PATCH" | "POST",
  suffix: string,
  body: unknown,
): Promise<LedgerState & Result> {
  const result = await send<Result>(method, `${ledgerEntryPath(bookId, entry)}${suffix}`, body, {
    "If-Match": entry.etag,
  });
  return { ...result, ...(await ledgerState(bookId)) };
}

/** 実行の一覧を全部読む（新しく始めた順。区切って返るので、next_cursor がなくなるまで続けて読む） */
async function allRuns(bookId: string): Promise<RunListItem[]> {
  const runs: RunListItem[] = [];
  let cursor: string | null = null;
  do {
    const query: string = cursor ? `?limit=200&cursor=${enc(cursor)}` : "?limit=200";
    const page: RunPage = await getJson<RunPage>(`${bookBase(bookId)}/runs${query}`);
    runs.push(...page.items);
    cursor = page.next_cursor;
  } while (cursor);
  return runs;
}

/** スパンを from（前に返した cursor。なければ最初）から全部読み、続きを読む位置と一緒に返す */
async function allSpans(bookId: string, runId: string, from = ""): Promise<{ spans: Span[]; cursor: string }> {
  const spans: Span[] = [];
  let cursor = from;
  for (;;) {
    const query = cursor ? `?limit=5000&cursor=${enc(cursor)}` : "?limit=5000";
    const page = await getJson<SpanPage>(`${bookBase(bookId)}/runs/${enc(runId)}/spans${query}`);
    spans.push(...page.items);
    cursor = page.next_cursor;
    if (!page.has_more) return { spans, cursor };
  }
}

/** 本の設定を直す。etag は画面が読んだときの印（ほかで直されていたら 412 で断られる）。
 *  etag がなければ、今の設定を読んでから直す（トグルのように、値を丸ごと決める操作だけで使う）。 */
async function updateSettings(bookId: string, changes: BookSettingsUpdate, etag?: string): Promise<BookSettings> {
  const current = etag ?? (await getJson<BookSettings>(`${bookBase(bookId)}/settings`)).etag;
  return send<BookSettings>("PATCH", `${bookBase(bookId)}/settings`, changes, { "If-Match": current });
}

/** チャットに送る中身（発言か、聞き返しへの答え） */
export type ChatMessage = components["schemas"]["ChatMessageCreate"];

/** 修正項目を足すときの中身。kind が rewrite なら、pages は章 1 つ。 */
export interface NewRevision {
  kind: RevisionKind;
  pages: string[];
  location: string;
  problem: string;
  request: string;
}

export const api = {
  health: () => getJson<ServerHealth>("/api/v1/server"),
  books: allBooks,
  book: (bookId: string) => getJson<BookSummary>(bookBase(bookId)),
  /** 新しい本。slug（公開用の名前）があれば、控えのリポジトリ book-<slug> も作る（#100）。 */
  createBook: (body: { name: string; slug?: string; simulate?: boolean }) =>
    send<NewBookSummary>("POST", "/api/v1/books", body),
  /** 本のフォルダを books/.trash/ に移す（消さない）。動いている本は断られる。 */
  deleteBook: (bookId: string) => send<BookTrashed>("DELETE", bookBase(bookId)),
  start: (bookId: string, fresh = false) => send<BookStatus>("POST", `${bookBase(bookId)}/loop:start`, { fresh }),
  stop: (bookId: string) => send<BookStatus>("POST", `${bookBase(bookId)}/loop:stop`),
  restart: (bookId: string) => send<BookStatus>("POST", `${bookBase(bookId)}/loop:restart`),

  documents: async (bookId: string): Promise<DomainDocument[]> =>
    (await getJson<PlanDocuments>(`${bookBase(bookId)}/documents`)).items,
  intake: (bookId: string) => getJson<IntakeState>(`${bookBase(bookId)}/intake`),
  /** 人の番を送る。エージェントのターンは仕事（job）として裏で動く（#149） */
  answer: (bookId: string, answers: IntakeAnswers, text: string) =>
    send<JobInfo>("POST", `${bookBase(bookId)}/intake/turns`, { answers, text }),
  /** 下書きを直す。etag は読んだときの draft_etag（ほかで書き換わっていれば 412） */
  editDraft: (bookId: string, draft: RequirementsDocument, etag: string) =>
    send<IntakeState>("PUT", `${bookBase(bookId)}/intake/draft`, draft, { "If-Match": etag }),
  /** 読んだときの下書き（etag）のまま、要件書の新しいバージョンを確定する */
  commit: (bookId: string, etag: string) =>
    send<CommittedRequirements>("POST", `${bookBase(bookId)}/intake:commit`, undefined, { "If-Match": etag }),
  placeResource: (bookId: string, file: File) =>
    sendFile<IntakeState>(`${bookBase(bookId)}/intake/resources/${enc(file.name)}`, file),
  removeResource: (bookId: string, name: string) =>
    send<IntakeState>("DELETE", `${bookBase(bookId)}/intake/resources/${enc(name)}`),
  assessChange: (bookId: string) => send<JobInfo>("POST", `${bookBase(bookId)}/intake/change:assess`),
  /** 仕事（長い処理）の様子（#149） */
  job: (jobId: string) => getJson<JobInfo>(`/api/v1/jobs/${enc(jobId)}`),
  cancelJob: (jobId: string) => send<JobInfo>("POST", `/api/v1/jobs/${enc(jobId)}:cancel`),
  decideChange: (bookId: string, decision: "partial" | "whole") =>
    send<ChangeDecided>("POST", `${bookBase(bookId)}/intake/change:decide`, { decision }),

  finish: (bookId: string) => getJson<FinishInfo>(`${bookBase(bookId)}/finish`),

  revisions: revisionsState,
  addRevision: async (bookId: string, body: NewRevision) => {
    await send<RevisionItem>("POST", `${bookBase(bookId)}/revisions`, body);
    return revisionsState(bookId);
  },
  setRevisionStatus: (bookId: string, item: RevisionItem, status: RevisionStatus) =>
    updateRevision(bookId, item, { status }),
  editRevision: (bookId: string, item: RevisionItem, body: { pages?: string[]; location?: string; request?: string }) =>
    updateRevision(bookId, item, body),
  /** 画面に出す名前を変える。etag は本を読んだときの印（summary.etag） */
  renameBook: (bookId: string, name: string, etag: string) =>
    send<BookSummary>("PATCH", bookBase(bookId), { name }, { "If-Match": etag }),
  /** 本の ID を移す。etag は読んだときの本の印（ほかで直されていれば 412） */
  changeBookId: (bookId: string, newId: string, etag: string) =>
    send<BookIdChange>("POST", `${bookBase(bookId)}:change-id`, { new_id: newId }, { "If-Match": etag }),
  bookSettings: (bookId: string) => getJson<BookSettings>(`${bookBase(bookId)}/settings`),
  updateSettings,
  loginStatus: () => getJson<LoginStatus>("/api/v1/agent-login"),
  saveLoginToken: (token: string) => send<LoginStatus>("PUT", "/api/v1/agent-login", { token }),
  clearLoginToken: () => send<LoginStatus>("DELETE", "/api/v1/agent-login"),
  verifyLogin: () => send<LoginStatus>("POST", "/api/v1/agent-login:verify"),
  publishSettings: () => getJson<PublishSettings>("/api/v1/publish-settings"),
  /** 公開の設定を置き換える。etag は読んだときの印（ほかで変えられていたら 412 で断られる） */
  savePublishSettings: (settings: PublishSettingsUpdate, etag: string) =>
    send<PublishSettings>("PUT", "/api/v1/publish-settings", settings, { "If-Match": etag }),
  publish: (bookId: string, target: PublishTarget) =>
    send<PublishResult>("POST", `${bookBase(bookId)}:publish`, { target }),
  /** 公開の先ごとに今出ているものと、戻せるリリース、配布の記録（#319） */
  deployments: (bookId: string) => getJson<Deployments>(`${bookBase(bookId)}/deployments`),
  publishConditions: (bookId: string) => getJson<PublishConditions>(`${bookBase(bookId)}/publish-conditions`),
  evaluations: (bookId: string) => getJson<Evaluations>(`${bookBase(bookId)}/evaluations`),
  evaluate: (bookId: string, target: PublishTarget) =>
    send<PublishedEvaluation>("POST", `${bookBase(bookId)}:evaluate`, { target }),
  evaluateWithLlm: (bookId: string, target: PublishTarget) =>
    send<JobInfo>("POST", `${bookBase(bookId)}:evaluate-with-llm`, { target }),
  /** 前にその公開の先に出したリリースを、作り直さずにもう一度出す（#319） */
  rollback: (bookId: string, target: PublishTarget, releaseId: string) =>
    send<PublishResult>("POST", `${bookBase(bookId)}:rollback`, { target, release_id: releaseId }),
  /** バージョンの記録（新しい順）。cursor は前のページの next_cursor */
  versions: (bookId: string, cursor?: string) =>
    getJson<VersionPage>(`${bookBase(bookId)}/versions${cursor ? `?cursor=${enc(cursor)}` : ""}`),
  backup: (bookId: string) => getJson<BackupStatus>(`${bookBase(bookId)}/backup`),
  /** 控えの先を決めてすぐ送る。etag は控えを読んだときの印 */
  setBackupRemote: (bookId: string, remoteUrl: string, etag: string) =>
    send<BackupStatus>("PUT", `${bookBase(bookId)}/backup`, { remote_url: remoteUrl }, { "If-Match": etag }),
  pushBackup: (bookId: string) => send<BackupStatus>("POST", `${bookBase(bookId)}/backup:push`),
  /** GitHub に book-<公開用の名前> の非公開リポジトリを作り、控えの先にして送る（#100）。 */
  createBackupRepository: (bookId: string, etag: string) =>
    send<BackupStatus>("POST", `${bookBase(bookId)}/backup:create-repository`, undefined, { "If-Match": etag }),
  chat: (bookId: string) => getJson<ChatState>(`${bookBase(bookId)}/chat`),
  /** 発言（または聞き返しへの答え）を送る。答えはエージェントが裏で考えるので、chat を読み直して待つ */
  sendChat: (bookId: string, body: ChatMessage) => send<ChatState>("POST", `${bookBase(bookId)}/chat/messages`, body),
  acceptChatProposal: (bookId: string, proposalId: string) =>
    send<ChatState>("POST", `${bookBase(bookId)}/chat/proposals/${enc(proposalId)}:accept`),
  ledger: ledgerState,
  links: (bookId: string) => getJson<LinksState>(`${bookBase(bookId)}/links`),
  libraryLinks: () => getJson<LinksState>("/api/v1/links"),
  approveLedgerEntry: (bookId: string, entry: LedgerEntry, replace = false) =>
    changeLedgerEntry<{ revisions_added: number }>(bookId, entry, "POST", ":approve", { replace }),
  approveAllLedgerEntries: async (bookId: string): Promise<LedgerBulkResult> => {
    const result = await send<components["schemas"]["LedgerBulkApproval"]>(
      "POST",
      `${bookBase(bookId)}/ledger:approve-all`,
    );
    return { ...result, ...(await ledgerState(bookId)) };
  },
  triageLedger: async (bookId: string): Promise<LedgerBulkResult> => {
    const result = await send<components["schemas"]["LedgerTriage"]>("POST", `${bookBase(bookId)}/ledger:triage`);
    return { ...result, ...(await ledgerState(bookId)) };
  },
  rejectLedgerEntry: (bookId: string, entry: LedgerEntry) =>
    changeLedgerEntry(bookId, entry, "POST", ":reject", undefined),
  replaceLedgerValue: (
    bookId: string,
    entry: LedgerEntry,
    body: { value: string; avoid?: string[] },
  ): Promise<LedgerReplaceResult> =>
    changeLedgerEntry<{ revisions_added: number }>(bookId, entry, "POST", ":replace-value", body),
  editLedgerEntry: (bookId: string, entry: LedgerEntry, body: { subject?: string; value?: string; avoid?: string[] }) =>
    changeLedgerEntry(bookId, entry, "PATCH", "", body),
  /** 機械の検査の誤りを、採用の修正項目として足す。added は足した数 */
  importCheckRevisions: async (bookId: string): Promise<RevisionsState & { added: number }> => {
    const result = await send<components["schemas"]["ImportedRevisions"]>(
      "POST",
      `${bookBase(bookId)}/revisions:import-checks`,
    );
    return { ...(await revisionsState(bookId)), added: result.added };
  },

  runs: allRuns,
  detail: (bookId: string, runId: string) => getJson<RunDetail>(`${bookBase(bookId)}/runs/${enc(runId)}`),
  spans: allSpans,
  metrics: (bookId: string, runId: string) => getJson<Metrics>(`${bookBase(bookId)}/runs/${enc(runId)}/metrics`),
  sessionLog: async (bookId: string, runId: string, logName: string, tail = 200) =>
    (await getJson<SessionLog>(`${bookBase(bookId)}/runs/${enc(runId)}/sessions/${enc(logName)}?tail=${tail}`)).entries,
  /** 画面のログイン（クッキー）の終わりと中身。外からのログインは ID 提供元（#283） */
  session: () => getJson<SessionInfo>("/api/v1/session"),
  /** 変化のイベント。after より後（なければ、今のいちばん新しい番号だけ） */
  events: (after?: number) => getJson<EventPage>(`/api/v1/events${after === undefined ? "" : `?after=${after}`}`),
  /** 変化のイベントを流し続ける口（SSE）。after より後から */
  eventStreamUrl: (after: number) => `/api/v1/events?after=${after}`,
};
