import { Link } from "@tanstack/react-router";
import { useMemo, useState } from "react";
import { useChapters } from "../api/hooks";
import type { ChapterItem, ChapterQuery } from "../api/models";
import { Button } from "../components/ui/button";
import { DataTable, dataColumns } from "../components/ui/DataTable";
import { Input } from "../components/ui/input";
import { SECTION_LABELS, chapterLink } from "../lib/router";

const STATUS_STYLE: Record<ChapterItem["status"], string> = {
  passed: "bg-lime-400/10 text-lime-300",
  needs_human: "bg-amber-400/10 text-amber-300",
  todo: "bg-white/5 text-slate-300",
};

const STATUS_OPTIONS: { value: NonNullable<ChapterQuery["status"]> | ""; label: string }[] = [
  { value: "", label: "すべて" },
  { value: "passed", label: "合格" },
  { value: "needs_human", label: "要確認" },
  { value: "todo", label: "これから" },
  { value: "waiting", label: "素材待ち" },
];

const ATTEMPT_OPTIONS = [
  { value: 0, label: "問わない" },
  { value: 1, label: "1 回以上" },
  { value: 2, label: "2 回以上" },
];

const column = dataColumns<ChapterItem>();

function chapterColumns(bookId: string) {
  return [
    column.accessor("id", {
      header: "章",
      meta: { className: "font-mono text-[12px] text-muted-foreground" },
    }),
    column.accessor("title", {
      header: "題",
      cell: ({ row: { original: chapter } }) => (
        <Link {...chapterLink(bookId, chapter.id)} className="font-medium text-slate-100 hover:underline">
          {chapter.title || chapter.id}
        </Link>
      ),
    }),
    column.accessor("status_label", {
      header: "状態",
      cell: ({ row: { original: chapter } }) => (
        <span className={`rounded-md px-1.5 py-0.5 text-[11px] ${STATUS_STYLE[chapter.status]}`}>
          {chapter.status_label}
        </span>
      ),
    }),
    column.accessor("attempts", {
      header: "試行",
      meta: { align: "right", className: "font-mono tabular-nums text-slate-300" },
    }),
    column.accessor("note", {
      header: "最後の結果",
      meta: { className: "max-w-md text-[12px] text-slate-400" },
    }),
  ];
}

/**
 * 章の一覧（一覧の型。#359、docs/design/ui.md 3 節）。設計書の並び順。
 * 状態・試行の数・言葉の絞り込みはサーバーで行い、区切って読む（章 1,000 を前提にする）。
 */
export function ChaptersPage({ bookId }: { bookId: string }) {
  const [status, setStatus] = useState<NonNullable<ChapterQuery["status"]> | "">("");
  const [minAttempts, setMinAttempts] = useState(0);
  const [words, setWords] = useState("");
  const filter = useMemo<ChapterQuery>(
    () => ({ ...(status ? { status } : {}), ...(minAttempts ? { min_attempts: minAttempts } : {}), q: words.trim() }),
    [status, minAttempts, words],
  );
  const { items, counts, error, hasMore, loadingMore, loadMore } = useChapters(bookId, filter);
  const columns = useMemo(() => chapterColumns(bookId), [bookId]);

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">{SECTION_LABELS.chapters}</h1>
        <p className="text-muted-foreground text-[13px]">
          {counts
            ? `合格 ${counts.passed}・要確認 ${counts.needs_human}・これから ${counts.todo}（うち素材待ち ${counts.waiting}）。設計書の並び順です。`
            : "設計書の並び順です。"}
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-3 text-[12.5px]">
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">状態</span>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value as NonNullable<ChapterQuery["status"]> | "")}
            className="border-input bg-background rounded-md border px-2 py-1.5 text-slate-100"
          >
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">試行の数</span>
          <select
            value={minAttempts}
            onChange={(event) => setMinAttempts(Number(event.target.value))}
            className="border-input bg-background rounded-md border px-2 py-1.5 text-slate-100"
          >
            {ATTEMPT_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label className="flex min-w-60 flex-1 flex-col gap-1">
          <span className="text-muted-foreground">章を探す（ID・題・最後の結果）</span>
          <Input value={words} onChange={(event) => setWords(event.target.value)} placeholder="例：ch05、関門" />
        </label>
      </div>
      {error && <p className="text-[12px] text-rose-400">{error}</p>}
      {items === null && !error ? (
        <div role="status" className="text-muted-foreground py-6 text-center text-[13px]">
          章を読み込んでいます…
        </div>
      ) : (
        <DataTable
          label="章の一覧"
          data={items ?? []}
          columns={columns}
          getRowId={(chapter) => chapter.id}
          empty={
            counts && counts.passed + counts.needs_human + counts.todo === 0
              ? "まだ章がありません。計画で設計書ができると、章が並びます。"
              : "当てはまる章はありません。絞り込みを変えてください。"
          }
        />
      )}
      {hasMore && (
        <Button type="button" variant="outline" disabled={loadingMore} onClick={() => void loadMore()}>
          {loadingMore ? "読んでいます…" : "もっと読む"}
        </Button>
      )}
    </div>
  );
}
