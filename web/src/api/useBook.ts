import { useCallback, useEffect, useState } from "react";
import { api } from "./client";
import type { BookSummary } from "./types";
import { useReloadOn } from "./useEvents";

/** 本の状態（Start・Stop の状態、いちばん新しい実行）。変化の知らせが来たら読み直す。 */
export function useBook(bookId: string | null) {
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
  }, [reload]);
  useReloadOn(
    {
      bookId,
      types: ["book.updated", "loop.changed", "run.updated", "intake.updated", "revisions.updated", "ledger.updated"],
    },
    reload,
  );

  return { summary, error, reload };
}
