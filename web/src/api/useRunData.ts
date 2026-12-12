import { useEffect, useRef, useState } from "react";
import { api } from "./client";
import type { Metrics, RunDetail, Span } from "./models";
import { useEvents, useEventsConnected } from "./useEvents";

export interface RunData {
  detail: RunDetail | null;
  spans: Span[];
  metrics: Metrics | null;
  connected: boolean;
  error: string | null;
}

/**
 * 実行 1 つの中身を読み、変化の知らせ（/api/v1/events）が来たら読み直す。
 * スパンは追記だけなので、前回の位置から先だけを読んでつなげる。
 */
export function useRunData(bookId: string | null, runId: string | null): RunData {
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [spans, setSpans] = useState<Span[]>([]);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const connected = useEventsConnected();
  const [error, setError] = useState<string | null>(null);
  const metricsTimer = useRef<number | null>(null);

  // 別の実行を開いたら、前の実行の中身を描画の途中で捨てる（効果の中で消すと、古い中身で 1 回描いてしまう）
  const runKey = `${bookId}/${runId}`;
  const [shownKey, setShownKey] = useState(runKey);
  if (shownKey !== runKey) {
    setShownKey(runKey);
    setDetail(null);
    setSpans([]);
    setMetrics(null);
    setError(null);
  }

  // 読んだスパンの続きの位置（増えた知らせが来たら、ここから先だけを読む）
  const spanCursor = useRef("");
  const loaded = useRef(false);

  useEffect(() => {
    if (!bookId || !runId) return;
    let cancelled = false;
    loaded.current = false;
    (async () => {
      try {
        const [initialDetail, initialSpans] = await Promise.all([api.detail(bookId, runId), api.spans(bookId, runId)]);
        if (cancelled) return;
        setDetail(initialDetail);
        setSpans(initialSpans.spans);
        spanCursor.current = initialSpans.cursor;
        loaded.current = true;
        refreshMetrics(bookId, runId);
      } catch (caught) {
        if (!cancelled) setError(String(caught));
      }
    })();
    return () => {
      cancelled = true;
      if (metricsTimer.current) window.clearTimeout(metricsTimer.current);
    };
    // refreshMetrics は ref だけを使う
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bookId, runId]);

  function refreshMetrics(book: string, run: string) {
    if (metricsTimer.current) window.clearTimeout(metricsTimer.current);
    metricsTimer.current = window.setTimeout(() => {
      api
        .metrics(book, run)
        .then(setMetrics)
        .catch(() => {});
    }, 800);
  }

  // 実行の知らせ：状態が変わったら概要を、スパンが増えたら続きだけを読む（resync なら両方）
  const reading = useRef(false);
  useEvents({ bookId, types: ["run.updated", "run.spans_appended"] }, (event) => {
    if (!bookId || !runId || !loaded.current) return;
    if (event && event.data.run_id !== runId) return;
    if (!event || event.type === "run.updated") {
      api
        .detail(bookId, runId)
        .then(setDetail)
        .catch(() => {});
    }
    if ((!event || event.type === "run.spans_appended") && !reading.current) {
      reading.current = true;
      api
        .spans(bookId, runId, spanCursor.current)
        .then((page) => {
          spanCursor.current = page.cursor;
          if (page.spans.length) setSpans((previous) => [...previous, ...page.spans]);
          refreshMetrics(bookId, runId);
        })
        .catch(() => {})
        .finally(() => {
          reading.current = false;
        });
    }
  });

  return { detail, spans, metrics, connected, error };
}

/** 1 秒ごとに再描画するための現在時刻（経過時間の表示用） */
export function useNow(intervalMs = 1000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), intervalMs);
    return () => window.clearInterval(timer);
  }, [intervalMs]);
  return now;
}
