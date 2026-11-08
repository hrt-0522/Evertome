import { useCallback, useEffect, useState } from "react";
import { api } from "./client";
import type { BookSummary } from "./types";

/** 本の状態（Start・Stop の状態、いちばん新しい実行）を数秒ごとに読み直す。 */
export function useBook(bookId: string | null, intervalMs = 3000) {
  const [summary, setSummary] = useState<BookSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(() => {
    if (!bookId) return;
    api
      .book(bookId)
      .then((value) => {
        setSummary(value);
        setError(null);
      })
      .catch((caught) => setError(String(caught)));
  }, [bookId]);

  // 別の本を開いたら、前の本の状態を描画の途中で捨てる
  const [shownBookId, setShownBookId] = useState(bookId);
  if (shownBookId !== bookId) {
    setShownBookId(bookId);
    setSummary(null);
  }

  useEffect(() => {
    reload();
    const timer = window.setInterval(reload, intervalMs);
    return () => window.clearInterval(timer);
  }, [reload, intervalMs]);

  return { summary, error, reload };
}
