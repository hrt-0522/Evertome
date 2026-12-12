import { problemMessage } from "../i18n/vocab";
import createClient from "openapi-fetch";
import type { paths } from "./schema";

/**
 * API の呼び出し口（openapi-fetch。#352、ADR 0049）。パス・値・答えの型は api/openapi.json から
 * 作った schema.d.ts で決まる（手で書かない）。
 *
 * ログイン（画面のクッキー。#151）：クッキーがない・切れたとき（401）は、まず「この Mac の上の画面」
 * としてクッキーを受け取りに行き（POST /session:local）、受け取れたら同じ要求を 1 回だけ送り直す。
 * 外から開いていて受け取れなければ、ログインの画面を出す（onUnauthenticated）。
 */

type FetchImpl = (request: Request) => Promise<Response>;

/** API の失敗（Problem Details。RFC 9457）。message は画面の言語の文（日本語は detail。#440） */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string | null;

  constructor(status: number, code: string | null, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

const unauthenticatedListeners = new Set<() => void>();

/** ログインの画面を出すための知らせを受け取る。 */
export function onUnauthenticated(listener: () => void): () => void {
  unauthenticatedListeners.add(listener);
  return () => unauthenticatedListeners.delete(listener);
}

function sessionKeeper(fetchImpl: FetchImpl) {
  let pending: Promise<boolean> | null = null;
  /** この Mac の上の画面なら、鍵なしでクッキーを受け取る。受け取れたら true。 */
  return function ensureSession(): Promise<boolean> {
    if (!pending) {
      pending = fetchImpl(new Request(new URL("/api/v1/session:local", origin()), { method: "POST" }))
        .then((response) => response.ok)
        .catch(() => false)
        .then((ok) => {
          if (!ok) unauthenticatedListeners.forEach((listener) => listener());
          // 次に 401 が来たら、もう一度試す（取り消された、期限が切れたなど）
          setTimeout(() => (pending = null), 1000);
          return ok;
        });
    }
    return pending;
  };
}

function origin(): string {
  return typeof window === "undefined" ? "http://localhost" : window.location.origin;
}

/** 401 なら、クッキーを受け取ってから 1 回だけ送り直す（断られた要求は何もしていない）。 */
function withSession(fetchImpl: FetchImpl): FetchImpl {
  const ensureSession = sessionKeeper(fetchImpl);
  return async (request) => {
    const retry = request.clone();
    const response = await fetchImpl(request);
    if (response.status !== 401) return response;
    return (await ensureSession()) ? fetchImpl(retry) : response;
  };
}

export function createHttp(fetchImpl: FetchImpl = (request) => globalThis.fetch(request)) {
  return createClient<paths>({ baseUrl: origin(), fetch: withSession(fetchImpl) });
}

interface Outcome<Data> {
  data?: Data;
  error?: unknown;
  response: Response;
}

/** openapi-fetch の答えから本文を取り出す。失敗は ApiError にして投げる。 */
export async function unwrap<Data>(call: Promise<Outcome<Data>>): Promise<Data> {
  const { data, error, response } = await call;
  if (response.ok) return data as Data;
  const problem = (typeof error === "object" && error !== null ? error : {}) as { detail?: unknown; code?: unknown };
  const code = typeof problem.code === "string" ? problem.code : null;
  const detail =
    typeof problem.detail === "string" ? problem.detail : `${response.status} ${response.statusText}`.trim();
  throw new ApiError(response.status, code, problemMessage(code, detail));
}

/** 画面が使う 1 つの呼び出し口 */
export const http = createHttp();
