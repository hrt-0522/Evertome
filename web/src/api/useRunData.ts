import { useEffect, useRef, useState } from "react";
import { api } from "./client";
import type { Metrics, RunDetail, Span } from "./types";

export interface RunData {
  detail: RunDetail | null;
  spans: Span[];
  metrics: Metrics | null;
  connected: boolean;
  error: string | null;
}

/**
 * 実行 1 つの中身を読み、Server-Sent Events で変化を受け取り続ける。
 * スパンは追記だけなので、前回の位置から先だけを受け取ってつなげる。
 */
export function useRunData(bookId: string | null, runId: string | null): RunData {
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [spans, setSpans] = useState<Span[]>([]);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [connected, setConnected] = useState(false);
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

  useEffect(() => {
    if (!bookId || !runId) return;
    let source: EventSource | null = null;
    let cancelled = false;

    const refreshMetrics = () => {
      if (metricsTimer.current) window.clearTimeout(metricsTimer.current);
      metricsTimer.current = window.setTimeout(() => {
        api
          .metrics(bookId, runId)
          .then((value) => !cancelled && setMetrics(value))
          .catch(() => {});
      }, 800);
    };

    (async () => {
      try {
        const [initialDetail, initialSpans] = await Promise.all([
          api.detail(bookId, runId),
          api.spans(bookId, runId, 0),
        ]);
        if (cancelled) return;
        setDetail(initialDetail);
        setSpans(initialSpans.spans);
        refreshMetrics();

        source = new EventSource(api.streamUrl(bookId, runId, initialSpans.offset));
        source.onopen = () => setConnected(true);
        source.onerror = () => setConnected(false);
        const patch = (key: keyof RunDetail) => (event: MessageEvent) => {
          const value = JSON.parse(event.data);
          setDetail((previous) => (previous ? { ...previous, [key]: value } : previous));
        };
        source.addEventListener("run", patch("run"));
        source.addEventListener("checkpoint", patch("checkpoint"));
        source.addEventListener("live", patch("live"));
        source.addEventListener("domain", patch("domain"));
        source.addEventListener("spans", (event) => {
          const payload = JSON.parse((event as MessageEvent).data) as { spans: Span[] };
          setSpans((previous) => [...previous, ...payload.spans]);
          refreshMetrics();
        });
      } catch (caught) {
        if (!cancelled) setError(String(caught));
      }
    })();

    return () => {
      cancelled = true;
      source?.close();
      setConnected(false);
      if (metricsTimer.current) window.clearTimeout(metricsTimer.current);
    };
  }, [bookId, runId]);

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
