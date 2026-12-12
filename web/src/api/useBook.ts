import { useBookSummary } from "./hooks";

/** 本の状態（Start・Stop の状態、いちばん新しい実行）。変化の知らせが来たら読み直す（queries.ts）。 */
export function useBook(bookId: string | null) {
  const { data, error, reload } = useBookSummary(bookId);
  return { summary: data, error, reload };
}
