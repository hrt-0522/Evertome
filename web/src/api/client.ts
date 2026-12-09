import type {
  BookIdChange,
  DomainDocument,
  IntakeState,
  Metrics,
  BookStatus,
  BookSummary,
  NewBookSummary,
  RunDetail,
  FinishInfo,
  ChatState,
  LedgerBulkResult,
  LedgerReplaceResult,
  LedgerState,
  LinksState,
  LoginStatus,
  RevisionKind,
  RevisionsState,
  RevisionStatus,
  PublishResult,
  PublishSettings,
  PublishTarget,
  RunRecord,
  Span,
  VersionHistory,
} from "./types";

let tokenPromise: Promise<string> | null = null;
const TOKEN_PROBLEM_HEADER = "X-Textbook-Token-Problem";

/** 操作に付けるトークン。画面に埋め込まれたものを使い、開発用サーバーのときだけ取りに行く。 */
function pageToken(): Promise<string> {
  if (!tokenPromise) {
    const meta = document.querySelector<HTMLMetaElement>('meta[name="textbook-token"]');
    const embedded = meta?.content ?? "";
    tokenPromise = embedded && !embedded.startsWith("__") ? Promise.resolve(embedded) : fetchToken();
  }
  return tokenPromise;
}

function fetchToken(): Promise<string> {
  return getJson<{ token: string }>("/api/v1/token").then((value) => value.token);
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
  const response = await fetch(path);
  if (!response.ok) throw new Error(await readError(response));
  return (await response.json()) as T;
}

/** 操作を送る。サーバーを起動し直してトークンが変わっていたら（mismatch）、
 *  今のトークンを取り直して 1 回だけ送り直す（断られた操作は何もしていないので、送り直してよい）。 */
async function send<T>(method: "POST" | "PUT" | "DELETE", path: string, body?: unknown): Promise<T> {
  const post = async () =>
    fetch(path, {
      method,
      headers: { "Content-Type": "application/json", "X-Textbook-Token": await pageToken() },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  let response = await post();
  if (response.status === 403 && response.headers.get(TOKEN_PROBLEM_HEADER) === "mismatch") {
    tokenPromise = fetchToken();
    response = await post();
  }
  if (!response.ok) throw new Error(await readError(response));
  return (await response.json()) as T;
}

/** ファイルの中身をそのまま送る（multipart にしない）。名前は path の ?name= に入れる。 */
async function sendFile<T>(path: string, file: Blob): Promise<T> {
  const post = async () =>
    fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream", "X-Textbook-Token": await pageToken() },
      body: file,
    });
  let response = await post();
  if (response.status === 403 && response.headers.get(TOKEN_PROBLEM_HEADER) === "mismatch") {
    tokenPromise = fetchToken();
    response = await post();
  }
  if (!response.ok) throw new Error(await readError(response));
  return (await response.json()) as T;
}

const enc = encodeURIComponent;
const bookBase = (bookId: string) => `/api/v1/books/${enc(bookId)}`;

export interface ServerHealth {
  ok: boolean;
  books_dir: string;
  started_at: number;
  code_outdated: boolean; // 道具を更新したあと、サーバーが古いコードのまま動いているか
  restart_command: string;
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
  health: () => getJson<ServerHealth>("/api/v1/health"),
  books: () => getJson<BookSummary[]>("/api/v1/books"),
  book: (bookId: string) => getJson<BookSummary>(bookBase(bookId)),
  /** 新しい本。slug（公開用の名前）があれば、控えのリポジトリ book-<slug> も作る（#100）。 */
  createBook: (body: { name: string; slug?: string; simulate?: boolean }) =>
    send<NewBookSummary>("POST", "/api/v1/books", body),
  /** 本のフォルダを books/.trash/ に移す（消さない）。動いている本は断られる。 */
  deleteBook: (bookId: string) => send<{ id: string; moved_to: string }>("DELETE", bookBase(bookId)),
  start: (bookId: string, fresh = false) => send<BookStatus>("POST", `${bookBase(bookId)}/start`, { fresh }),
  stop: (bookId: string) => send<BookStatus>("POST", `${bookBase(bookId)}/stop`),
  restart: (bookId: string) => send<BookStatus>("POST", `${bookBase(bookId)}/restart`),

  documents: (bookId: string) => getJson<DomainDocument[]>(`${bookBase(bookId)}/documents`),
  intake: (bookId: string) => getJson<IntakeState>(`${bookBase(bookId)}/intake`),
  answer: (bookId: string, answers: Record<string, unknown>, text: string) =>
    send<IntakeState>("POST", `${bookBase(bookId)}/intake/answer`, { answers, text }),
  editDraft: (bookId: string, draft: Record<string, unknown>) =>
    send<IntakeState>("PUT", `${bookBase(bookId)}/intake/draft`, draft),
  commit: (bookId: string) =>
    send<{ version: { number: number }; status: BookStatus }>("POST", `${bookBase(bookId)}/intake/commit`),
  placeResource: (bookId: string, file: File) =>
    sendFile<IntakeState>(`${bookBase(bookId)}/intake/resources?name=${enc(file.name)}`, file),
  removeResource: (bookId: string, name: string) =>
    send<IntakeState>("DELETE", `${bookBase(bookId)}/intake/resources/${enc(name)}`),
  assessChange: (bookId: string) => send<IntakeState>("POST", `${bookBase(bookId)}/intake/change/assess`),
  decideChange: (bookId: string, decision: "partial" | "whole") =>
    send<{ status: BookStatus }>("POST", `${bookBase(bookId)}/intake/change/decide`, { decision }),

  finish: (bookId: string) => getJson<FinishInfo>(`${bookBase(bookId)}/finish`),

  revisions: (bookId: string) => getJson<RevisionsState>(`${bookBase(bookId)}/revisions`),
  addRevision: (bookId: string, body: NewRevision) =>
    send<RevisionsState>("POST", `${bookBase(bookId)}/revisions`, body),
  setRevisionStatus: (bookId: string, itemId: string, status: RevisionStatus) =>
    send<RevisionsState>("POST", `${bookBase(bookId)}/revisions/${enc(itemId)}/status`, { status }),
  editRevision: (bookId: string, itemId: string, body: { pages?: string[]; location?: string; request?: string }) =>
    send<RevisionsState>("PUT", `${bookBase(bookId)}/revisions/${enc(itemId)}`, body),
  renameBook: (bookId: string, name: string) => send<BookSummary>("POST", `${bookBase(bookId)}/name`, { name }),
  changeBookId: (bookId: string, newId: string) =>
    send<BookIdChange>("POST", `${bookBase(bookId)}/id`, { new_id: newId }),
  setVerifyCode: (bookId: string, enabled: boolean) =>
    send<BookSummary>("POST", `${bookBase(bookId)}/settings/verify-code`, { enabled }),
  setVerifyDomains: (bookId: string, domains: string[]) =>
    send<BookSummary>("POST", `${bookBase(bookId)}/settings/verify-domains`, { domains }),
  loginStatus: () => getJson<LoginStatus>("/api/v1/login"),
  saveLoginToken: (token: string) => send<LoginStatus>("POST", "/api/v1/login", { token }),
  clearLoginToken: () => send<LoginStatus>("DELETE", "/api/v1/login"),
  verifyLogin: () => send<LoginStatus>("POST", "/api/v1/login/verify"),
  publishSettings: () => getJson<PublishSettings>("/api/v1/publish/settings"),
  savePublishSettings: (settings: PublishSettings) =>
    send<PublishSettings>("POST", "/api/v1/publish/settings", settings),
  setPublishSlug: (bookId: string, slug: string) =>
    send<BookSummary>("POST", `${bookBase(bookId)}/settings/publish-slug`, { slug }),
  publish: (bookId: string, target: PublishTarget) =>
    send<PublishResult>("POST", `${bookBase(bookId)}/publish`, { target }),
  versions: (bookId: string) => getJson<VersionHistory>(`${bookBase(bookId)}/versions`),
  setBackupRemote: (bookId: string, remoteUrl: string) =>
    send<VersionHistory>("POST", `${bookBase(bookId)}/versions/backup`, { remote_url: remoteUrl }),
  pushBackup: (bookId: string) => send<VersionHistory>("POST", `${bookBase(bookId)}/versions/push`),
  /** GitHub に book-<公開用の名前> の非公開リポジトリを作り、控えの先にして送る（#100）。 */
  createBackupRepository: (bookId: string) =>
    send<VersionHistory>("POST", `${bookBase(bookId)}/versions/backup-repository`),
  setAutoRevise: (bookId: string, enabled: boolean) =>
    send<RevisionsState>("POST", `${bookBase(bookId)}/revisions/auto`, { enabled }),
  chat: (bookId: string) => getJson<ChatState>(`${bookBase(bookId)}/chat`),
  sendChat: (bookId: string, body: { text: string; answers: Record<string, unknown>; page: string }) =>
    send<ChatState>("POST", `${bookBase(bookId)}/chat/message`, body),
  acceptChatProposal: (bookId: string, proposalId: string) =>
    send<ChatState>("POST", `${bookBase(bookId)}/chat/proposals/${enc(proposalId)}/accept`),
  ledger: (bookId: string) => getJson<LedgerState>(`${bookBase(bookId)}/ledger`),
  links: (bookId: string) => getJson<LinksState>(`${bookBase(bookId)}/links`),
  libraryLinks: () => getJson<LinksState>("/api/v1/links"),
  approveLedgerEntry: (bookId: string, entryId: string, replace = false) =>
    send<LedgerState>("POST", `${bookBase(bookId)}/ledger/${enc(entryId)}/approve${replace ? "?replace=true" : ""}`),
  approveAllLedgerEntries: (bookId: string) => send<LedgerBulkResult>("POST", `${bookBase(bookId)}/ledger/approve-all`),
  triageLedger: (bookId: string) => send<LedgerBulkResult>("POST", `${bookBase(bookId)}/ledger/triage`),
  rejectLedgerEntry: (bookId: string, entryId: string) =>
    send<LedgerState>("POST", `${bookBase(bookId)}/ledger/${enc(entryId)}/reject`),
  replaceLedgerValue: (bookId: string, entryId: string, body: { value: string; avoid?: string[] }) =>
    send<LedgerReplaceResult>("PUT", `${bookBase(bookId)}/ledger/${enc(entryId)}/replace`, body),
  editLedgerEntry: (bookId: string, entryId: string, body: { subject?: string; value?: string; avoid?: string[] }) =>
    send<LedgerState>("PUT", `${bookBase(bookId)}/ledger/${enc(entryId)}`, body),
  importCheckRevisions: (bookId: string) =>
    send<RevisionsState & { added: number }>("POST", `${bookBase(bookId)}/revisions/import-checks`),

  runs: (bookId: string) => getJson<RunRecord[]>(`${bookBase(bookId)}/runs`),
  detail: (bookId: string, runId: string) => getJson<RunDetail>(`${bookBase(bookId)}/runs/${enc(runId)}`),
  spans: (bookId: string, runId: string, offset = 0) =>
    getJson<{ spans: Span[]; offset: number }>(`${bookBase(bookId)}/runs/${enc(runId)}/spans?offset=${offset}`),
  metrics: (bookId: string, runId: string) => getJson<Metrics>(`${bookBase(bookId)}/runs/${enc(runId)}/metrics`),
  sessionLog: (bookId: string, runId: string, logName: string, tail = 200) =>
    getJson<Record<string, unknown>[]>(`${bookBase(bookId)}/runs/${enc(runId)}/sessions/${enc(logName)}?tail=${tail}`),
  streamUrl: (bookId: string, runId: string, offset: number) =>
    `${bookBase(bookId)}/runs/${enc(runId)}/stream?offset=${offset}`,
};
