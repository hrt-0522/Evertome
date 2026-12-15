import { graphName, publishTargetName, yourTurnTitle } from "../i18n/vocab";
import { Link, useNavigate } from "@tanstack/react-router";
import type { TFunction } from "i18next";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { useStatus } from "../api/hooks";
import type { BookStatusRow } from "../api/models";
import { DataTable, dataColumns } from "../components/ui/DataTable";
import { yourTurnTarget } from "../lib/bookOverview";
import {
  SHELL_LABELS,
  STATUS_WAITS,
  type StatusSearch,
  type StatusWait,
  bookLink,
  bookSettingsLink,
  chaptersLink,
  releasesLink,
  tracesLink,
} from "../lib/router";
import { backupText, placeText, publishText, waitText } from "../lib/statusBoard";

const WAIT_STYLE: Record<StatusWait, string> = {
  quota: "bg-warning/10 text-warning",
  person: "bg-primary/10 text-primary",
  assets: "bg-function/10 text-function",
};

const column = dataColumns<BookStatusRow>();

function phaseText(row: BookStatusRow, t: TFunction): string {
  const phase = row.phase ? graphName(row.phase, row.phase_label) : "―";
  if (row.alive) return t("status.phase.alive", { phase });
  return row.desired === "running" ? t("status.phase.wanted", { phase }) : t("status.phase.stopped", { phase });
}

const BACKUP_STYLE: Record<BookStatusRow["backup"]["state"], string> = {
  none: "text-muted-foreground",
  ok: "text-foreground",
  behind: "text-warning",
  error: "text-destructive",
};

/** 表の列。見出しと中の言葉は、今の言語で作る */
function makeColumns(t: TFunction) {
  return [
    column.accessor("title", {
      header: t("status.columns.book"),
      cell: ({ row: { original: row } }) => (
        <Link {...bookLink(row.book_id)} className="text-foreground font-medium hover:underline">
          {row.title}
        </Link>
      ),
    }),
    column.display({
      id: "phase",
      header: t("status.columns.phase"),
      meta: { className: "text-[12.5px] text-foreground" },
      cell: ({ row: { original: row } }) =>
        row.error ? <span className="text-destructive">{row.error}</span> : phaseText(row, t),
    }),
    column.display({
      id: "place",
      header: t("status.columns.place"),
      meta: { className: "text-[12.5px]" },
      cell: ({ row: { original: row } }) =>
        row.alive ? (
          <Link
            {...tracesLink({ book: row.book_id, ...(row.place?.chapter_id ? { chapter: row.place.chapter_id } : {}) })}
            className="text-foreground hover:underline"
          >
            {placeText(row.place)}
          </Link>
        ) : (
          <span className="text-muted-foreground">―</span>
        ),
    }),
    column.display({
      id: "waits",
      header: t("status.columns.waits"),
      cell: ({ row: { original: row } }) =>
        row.waits.length === 0 ? (
          <span className="text-muted-foreground text-[12px]">{t("status.none")}</span>
        ) : (
          <ul className="flex flex-wrap gap-1">
            {row.waits.map((wait) => (
              <li key={wait.kind} className={`rounded-md px-1.5 py-0.5 text-[11px] ${WAIT_STYLE[wait.kind]}`}>
                {waitText(wait)}
              </li>
            ))}
          </ul>
        ),
    }),
    column.accessor("set_aside", {
      header: t("status.columns.setAside"),
      meta: { align: "right", className: "font-mono tabular-nums" },
      cell: ({ row: { original: row } }) =>
        row.set_aside > 0 ? (
          <Link {...chaptersLink(row.book_id)} className="text-warning hover:underline">
            {row.set_aside}
          </Link>
        ) : (
          <span className="text-muted-foreground">0</span>
        ),
    }),
    column.display({
      id: "yourTurn",
      header: t("status.columns.yourTurn"),
      cell: ({ row: { original: row } }) =>
        row.your_turn.length === 0 ? (
          <span className="text-muted-foreground text-[12px]">{t("status.none")}</span>
        ) : (
          <ul className="space-y-0.5 text-[12.5px]">
            {row.your_turn.map((item) => {
              const target = yourTurnTarget(row.book_id, item.id);
              const title = yourTurnTitle(item.id, item.title);
              const text = item.count === null ? title : t("status.countSuffix", { title, count: item.count });
              return (
                <li key={item.id}>
                  {target.link ? (
                    <Link {...target.link} className="text-primary hover:underline">
                      {text}
                    </Link>
                  ) : (
                    <Link {...bookLink(row.book_id)} hash={target.anchor} className="text-primary hover:underline">
                      {text}
                    </Link>
                  )}
                </li>
              );
            })}
          </ul>
        ),
    }),
    column.display({
      id: "backup",
      header: t("status.columns.backup"),
      meta: { className: "text-[12.5px]" },
      cell: ({ row: { original: row } }) => (
        <Link {...bookSettingsLink(row.book_id)} className={`hover:underline ${BACKUP_STYLE[row.backup.state]}`}>
          {backupText(row.backup)}
          {row.backup.error && <span className="text-destructive/80 block text-[11px]">{row.backup.error}</span>}
        </Link>
      ),
    }),
    column.display({
      id: "publish",
      header: t("status.columns.publish"),
      meta: { className: "text-[12.5px]" },
      cell: ({ row: { original: row } }) =>
        row.publish_slug === null ? (
          <span className="text-muted-foreground">{t("status.noSlug")}</span>
        ) : (
          <Link {...releasesLink(row.book_id)} className="text-foreground block hover:underline">
            <span className="text-muted-foreground font-mono text-[11.5px]">{row.publish_slug}</span>
            <dl className="mt-0.5 space-y-0.5">
              {row.publish.map((item) => (
                <div key={item.target} className="flex gap-1.5">
                  <dt className="text-muted-foreground">{publishTargetName(item.target)}</dt>
                  <dd className={item.changes_since ? "text-warning" : undefined}>{publishText(item)}</dd>
                </div>
              ))}
            </dl>
          </Link>
        ),
    }),
  ];
}

const SELECT_CLASS = "border-input bg-background rounded-md border px-2 py-1.5 text-foreground";

/**
 * 状態（全体の画面。#379、docs/design/ui.md 9 節）。全部の本を 1 行ずつ並べ、今どのエージェントが動き、
 * 何を待っているかを見張る。本の一覧（本を選んで始める場所）とは問いが違うので分ける。
 * 待ちの種類で絞り、URL に残す。
 */
export function StatusPage({ search }: { search: StatusSearch }) {
  const { t } = useTranslation();
  const columns = useMemo(() => makeColumns(t), [t]);
  const navigate = useNavigate();
  const { data, error } = useStatus(search.wait ? { wait: search.wait } : {});
  const update = (wait: StatusWait | undefined) =>
    void navigate({ to: "/status", search: wait ? { wait } : {}, replace: true });

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div>
        <h1 className="text-foreground text-xl font-semibold">{SHELL_LABELS.status}</h1>
        <p className="text-muted-foreground text-[13px]">{t("status.about")}</p>
      </div>
      <div className="flex flex-wrap items-end gap-3 text-[12.5px]">
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">{t("status.waitFilter")}</span>
          <select
            aria-label={t("status.waitFilter")}
            value={search.wait ?? ""}
            onChange={(event) => update((event.target.value || undefined) as StatusWait | undefined)}
            className={SELECT_CLASS}
          >
            <option value="">{t("status.all")}</option>
            {STATUS_WAITS.map((wait) => (
              <option key={wait} value={wait}>
                {t(`status.wait.${wait}`)}
              </option>
            ))}
          </select>
        </label>
        {data && (
          <p className="text-muted-foreground pb-1.5" aria-live="polite">
            {t("status.yourTurnTotal", { count: data.your_turn })}
          </p>
        )}
      </div>
      {error && <p className="text-destructive text-[12px]">{error}</p>}
      {data === null && !error ? (
        <div role="status" className="text-muted-foreground py-6 text-center text-[13px]">
          {t("status.loading")}
        </div>
      ) : (
        <DataTable
          label={t("status.table")}
          data={data?.items ?? []}
          columns={columns}
          getRowId={(row) => row.book_id}
          empty={search.wait ? t("status.emptyFiltered") : t("status.empty")}
        />
      )}
    </div>
  );
}
