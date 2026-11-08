import type {
  DomainDocument,
  IntakeState,
  Metrics,
  BookStatus,
  BookSummary,
  RunDetail,
  RunRecord,
  Span,
} from "./types";

let tokenPromise: Promise<string> | null = null;

/** 操作に付けるトークン。画面に埋め込まれたものを使い、開発用サーバーのときだけ取りに行く。 */
function pageToken(): Promise<string> {
  if (!tokenPromise) {
    const meta = document.querySelector<HTMLMetaElement>('meta[name="textbook-token"]');
    const embedded = meta?.content ?? "";
    tokenPromise =
      embedded && !embedded.startsWith("__")
        ? Promise.resolve(embedded)
        : getJson<{ token: string }>("/api/token").then((value) => value.token);
  }
  return tokenPromise;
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

async function send<T>(method: "POST" | "PUT", path: string, body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: { "Content-Type": "application/json", "X-Textbook-Token": await pageToken() },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) throw new Error(await readError(response));
  return (await response.json()) as T;
}

const enc = encodeURIComponent;
const bookBase = (bookId: string) => `/api/books/${enc(bookId)}`;

export const api = {
  books: () => getJson<BookSummary[]>("/api/books"),
  book: (bookId: string) => getJson<BookSummary>(bookBase(bookId)),
  createBook: (body: { name: string; simulate?: boolean }) => send<BookSummary>("POST", "/api/books", body),
  start: (bookId: string, fresh = false) => send<BookStatus>("POST", `${bookBase(bookId)}/start`, { fresh }),
  stop: (bookId: string) => send<BookStatus>("POST", `${bookBase(bookId)}/stop`),

  documents: (bookId: string) => getJson<DomainDocument[]>(`${bookBase(bookId)}/documents`),
  intake: (bookId: string) => getJson<IntakeState>(`${bookBase(bookId)}/intake`),
  answer: (bookId: string, answers: Record<string, unknown>, text: string) =>
    send<IntakeState>("POST", `${bookBase(bookId)}/intake/answer`, { answers, text }),
  editDraft: (bookId: string, draft: Record<string, unknown>) =>
    send<IntakeState>("PUT", `${bookBase(bookId)}/intake/draft`, draft),
  commit: (bookId: string) =>
    send<{ version: { number: number }; status: BookStatus }>("POST", `${bookBase(bookId)}/intake/commit`),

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
