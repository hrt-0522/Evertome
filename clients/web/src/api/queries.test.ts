import { afterEach, describe, expect, it, vi } from "vitest";
import { createInvalidationBatcher, keysForEvent, queryKeys } from "./queries";
import type { EventMessage } from "./models";

function event(type: EventMessage["type"], bookId: string | null = "b1"): EventMessage {
  return {
    id: 1,
    type,
    book_id: bookId,
    data: { changed: null, created: null, deleted: null, job_id: null, run_id: null },
    time: "2026-12-12T00:00:00Z",
  };
}

describe("keysForEvent（知らせが来たら、その資源の控えだけ読み直す。#352）", () => {
  it("修正項目の知らせは、その本の修正項目と本のまとめ", () => {
    expect(keysForEvent(event("revisions.updated"))).toEqual([
      queryKeys.revisions("b1"),
      queryKeys.book("b1"),
      queryKeys.chapters("b1"),
      queryKeys.books(),
      queryKeys.status(),
    ]);
  });

  it("本の知らせは、本の一覧とその本", () => {
    expect(keysForEvent(event("book.updated"))).toEqual([
      queryKeys.books(),
      queryKeys.book("b1"),
      queryKeys.chapters("b1"),
      queryKeys.status(),
    ]);
  });

  it("初めて見えた本の知らせは、その本の控えを全部と、待っている仕事を読み直す（#467）", () => {
    // サーバーは初めて見た本の印を覚えるだけで、それまでの変化（仕事の終わりなど）を個別には知らせない
    const created = { ...event("book.updated"), data: { ...event("book.updated").data, created: true } };
    expect(keysForEvent(created)).toEqual([["book", "b1"], ["job"], queryKeys.books(), queryKeys.status()]);
  });

  it("スパンが増えた知らせは、その本の実行と、スパンから作る仕事の単位のトレースと、日ごとの費用（#349・#541）", () => {
    expect(keysForEvent(event("run.spans_appended"))).toEqual([
      queryKeys.runs("b1"),
      queryKeys.traces("b1"),
      queryKeys.libraryTraces(),
      queryKeys.usage(),
    ]);
  });

  it("仕事の知らせは、仕事の様子と、要件定義とチャットの対話と、日ごとの費用（チャットの費用も入る。#541）", () => {
    expect(keysForEvent(event("job.updated"))).toEqual([
      ["job"],
      queryKeys.intake("b1"),
      queryKeys.chat("b1"),
      queryKeys.usage(),
    ]);
  });

  it("本のない知らせ（サーバー）は、サーバーの様子", () => {
    expect(keysForEvent(event("server.updated", null))).toEqual([queryKeys.server(), queryKeys.agentLogin()]);
  });

  it("あなたの番・待ち・今の場所が変わる知らせは、状態の画面も読み直す（#379）", () => {
    for (const type of [
      "book.updated",
      "loop.changed",
      "run.updated",
      "intake.updated",
      "revisions.updated",
    ] as const) {
      expect(keysForEvent(event(type))).toContainEqual(queryKeys.status());
    }
    expect(keysForEvent(event("intake.updated"))).toContainEqual(queryKeys.books());
    expect(keysForEvent(event("loop.changed", null))).toContainEqual(queryKeys.status());
  });

  it("本の知らせは、ほかの本の控えに当たらない（鍵の頭が本ごと）", () => {
    const [revisions] = keysForEvent(event("revisions.updated", "b2"));
    expect(revisions).not.toEqual(queryKeys.revisions("b1"));
  });
});

describe("createInvalidationBatcher（続けて来た知らせは、まとめて 1 回だけ読み直す）", () => {
  afterEach(() => vi.useRealTimers());

  it("間に来た同じ控えは 1 回だけ、間が過ぎてから読み直す", () => {
    vi.useFakeTimers();
    const invalidate = vi.fn();
    const batcher = createInvalidationBatcher(invalidate, 300);
    batcher.add([queryKeys.runs("b1")]);
    batcher.add([queryKeys.runs("b1"), queryKeys.book("b1")]);
    expect(invalidate).not.toHaveBeenCalled();
    vi.advanceTimersByTime(300);
    expect(invalidate.mock.calls).toEqual([[queryKeys.runs("b1")], [queryKeys.book("b1")]]);
  });

  it("clear すると、待っていた分は読み直さない", () => {
    vi.useFakeTimers();
    const invalidate = vi.fn();
    const batcher = createInvalidationBatcher(invalidate, 300);
    batcher.add([queryKeys.runs("b1")]);
    batcher.clear();
    vi.advanceTimersByTime(300);
    expect(invalidate).not.toHaveBeenCalled();
  });
});
