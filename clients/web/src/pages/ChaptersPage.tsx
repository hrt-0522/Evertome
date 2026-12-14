import { chapterStatusName, noteText } from "../i18n/vocab";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import { Link } from "@tanstack/react-router";
import { useMemo, useState } from "react";
import { useChapters } from "../api/hooks";
import type { ChapterItem, ChapterQuery } from "../api/models";
import { Button } from "../components/ui/button";
import { DataTable, dataColumns } from "../components/ui/DataTable";
import { Input } from "../components/ui/input";
import { SECTION_LABELS, chapterLink } from "../lib/router";

const STATUS_STYLE: Record<ChapterItem["status"], string> = {
  passed: "bg-success/10 text-success",
  needs_human: "bg-warning/10 text-warning",
  todo: "bg-muted text-foreground",
};

const STATUS_OPTIONS: {
  value: NonNullable<ChapterQuery["status"]> | "";
  key: "all" | NonNullable<ChapterQuery["status"]>;
}[] = [
  { value: "", key: "all" },
  { value: "passed", key: "passed" },
  { value: "needs_human", key: "needs_human" },
  { value: "todo", key: "todo" },
  { value: "waiting", key: "waiting" },
];

const ATTEMPT_OPTIONS = [
  { value: 0, key: "any" },
  { value: 1, key: "one" },
  { value: 2, key: "two" },
] as const;

const column = dataColumns<ChapterItem>();

function chapterColumns(bookId: string, t: TFunction) {
  return [
    column.accessor("id", {
      header: t("chapters.column.id"),
      meta: { className: "font-mono text-[12px] text-muted-foreground" },
    }),
    column.accessor("title", {
      header: t("chapters.column.title"),
      cell: ({ row: { original: chapter } }) => (
        <Link {...chapterLink(bookId, chapter.id)} className="text-foreground font-medium hover:underline">
          {chapter.title || chapter.id}
        </Link>
      ),
    }),
    column.accessor("status", {
      header: t("chapters.column.status"),
      cell: ({ row: { original: chapter } }) => (
        <span className={`rounded-md px-1.5 py-0.5 text-[11px] ${STATUS_STYLE[chapter.status]}`}>
          {chapterStatusName(chapter.status, chapter.waiting_for)}
        </span>
      ),
    }),
    column.accessor("attempts", {
      header: t("chapters.column.attempts"),
      meta: { align: "right", className: "font-mono tabular-nums text-foreground" },
    }),
    column.accessor((chapter) => noteText(chapter), {
      id: "note",
      header: t("chapters.column.note"),
      meta: { className: "max-w-md text-[12px] text-muted-foreground" },
    }),
  ];
}

/**
 * 章の一覧（一覧の型。#359、docs/design/ui.md 3 節）。設計書の並び順。
 * 状態・試行の数・言葉の絞り込みはサーバーで行い、区切って読む（章 1,000 を前提にする）。
 */
export function ChaptersPage({ bookId }: { bookId: string }) {
  const { t } = useTranslation();
  const [status, setStatus] = useState<NonNullable<ChapterQuery["status"]> | "">("");
  const [minAttempts, setMinAttempts] = useState(0);
  const [words, setWords] = useState("");
  const filter = useMemo<ChapterQuery>(
    () => ({ ...(status ? { status } : {}), ...(minAttempts ? { min_attempts: minAttempts } : {}), q: words.trim() }),
    [status, minAttempts, words],
  );
  const { items, counts, error, hasMore, loadingMore, loadMore } = useChapters(bookId, filter);
  const columns = useMemo(() => chapterColumns(bookId, t), [bookId, t]);

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div>
        <h1 className="text-foreground text-xl font-semibold">{SECTION_LABELS.chapters}</h1>
        <p className="text-muted-foreground text-[13px]">
          {counts
            ? t("chapters.counts", {
                passed: counts.passed,
                needsHuman: counts.needs_human,
                todo: counts.todo,
                waiting: counts.waiting,
              })
            : t("chapters.order")}
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-3 text-[12.5px]">
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">{t("chapters.statusFilter")}</span>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value as NonNullable<ChapterQuery["status"]> | "")}
            className="border-input bg-background text-foreground rounded-md border px-2 py-1.5"
          >
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {t(`chapters.status.${option.key}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">{t("chapters.attemptsFilter")}</span>
          <select
            value={minAttempts}
            onChange={(event) => setMinAttempts(Number(event.target.value))}
            className="border-input bg-background text-foreground rounded-md border px-2 py-1.5"
          >
            {ATTEMPT_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {t(`chapters.attempts.${option.key}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="flex min-w-60 flex-1 flex-col gap-1">
          <span className="text-muted-foreground">{t("chapters.search")}</span>
          <Input
            value={words}
            onChange={(event) => setWords(event.target.value)}
            placeholder={t("chapters.searchPlaceholder")}
          />
        </label>
      </div>
      {error && <p className="text-destructive text-[12px]">{error}</p>}
      {items === null && !error ? (
        <div role="status" className="text-muted-foreground py-6 text-center text-[13px]">
          {t("chapters.loading")}
        </div>
      ) : (
        <DataTable
          label={t("chapters.list")}
          data={items ?? []}
          columns={columns}
          getRowId={(chapter) => chapter.id}
          empty={
            counts && counts.passed + counts.needs_human + counts.todo === 0
              ? t("chapters.empty")
              : t("chapters.emptyFiltered")
          }
        />
      )}
      {hasMore && (
        <Button type="button" variant="outline" disabled={loadingMore} onClick={() => void loadMore()}>
          {loadingMore ? t("chapters.loadingMore") : t("chapters.loadMore")}
        </Button>
      )}
    </div>
  );
}
