import { describe, expect, it, vi } from "vitest";
import { ApiError, createHttp, unwrap } from "./http";

function json(status: number, body: unknown, type = "application/json"): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": type } });
}

describe("http（openapi-fetch の呼び出し口。#352）", () => {
  it("型付きのパスで呼び、本文を返す", async () => {
    const fetchImpl = vi.fn(async (request: Request) => {
      expect(new URL(request.url).pathname).toBe("/api/v1/books/b1/finish");
      return json(200, { state: "none" });
    });
    const http = createHttp(fetchImpl);
    const body = await unwrap(http.GET("/api/v1/books/{book_id}/finish", { params: { path: { book_id: "b1" } } }));
    expect(body).toEqual({ state: "none" });
  });

  it("401 なら、この Mac の上の画面としてクッキーを受け取り、1 回だけ送り直す（本文も同じ）", async () => {
    const seen: string[] = [];
    let first = true;
    const fetchImpl = vi.fn(async (request: Request) => {
      const path = new URL(request.url).pathname;
      seen.push(`${request.method} ${path} ${request.method === "GET" ? "" : await request.text()}`.trim());
      if (path.endsWith("session:local")) return new Response(null, { status: 204 });
      if (first) {
        first = false;
        return json(401, { status: 401, code: "unauthenticated", detail: "ログインが要ります" });
      }
      return json(200, { ok: true });
    });
    const http = createHttp(fetchImpl);
    await unwrap(
      http.POST("/api/v1/books/{book_id}/loop:start", { params: { path: { book_id: "b1" } }, body: { fresh: true } }),
    );
    expect(seen).toEqual([
      'POST /api/v1/books/b1/loop:start {"fresh":true}',
      "POST /api/v1/session:local",
      'POST /api/v1/books/b1/loop:start {"fresh":true}',
    ]);
  });

  it("失敗は Problem Details の detail・code・status を持つ ApiError にする", async () => {
    const fetchImpl = vi.fn(async () =>
      json(
        412,
        { title: "Precondition Failed", status: 412, code: "precondition_failed", detail: "ほかで直されました" },
        "application/problem+json",
      ),
    );
    const http = createHttp(fetchImpl);
    const caught = await unwrap(
      http.GET("/api/v1/books/{book_id}/settings", { params: { path: { book_id: "b1" } } }),
    ).catch((error: unknown) => error);
    expect(caught).toBeInstanceOf(ApiError);
    expect(caught).toMatchObject({ status: 412, code: "precondition_failed", message: "ほかで直されました" });
  });

  it("本文が JSON でない失敗は、状態の番号を出す", async () => {
    const fetchImpl = vi.fn(async () => new Response("oops", { status: 502, statusText: "Bad Gateway" }));
    const http = createHttp(fetchImpl);
    const caught = await unwrap(http.GET("/api/v1/server")).catch((error: unknown) => error);
    expect(caught).toMatchObject({ status: 502, message: "502 Bad Gateway" });
  });
});
