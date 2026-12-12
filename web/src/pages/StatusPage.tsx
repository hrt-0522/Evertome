import { Link, useNavigate } from "@tanstack/react-router";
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
  chaptersLink,
  releasesLink,
  tracesLink,
} from "../lib/router";
import { backupText, placeText, publishText, waitText } from "../lib/statusBoard";

export const WAIT_LABELS: Record<StatusWait, string> = {
  quota: "利用枠の戻り待ち",
  person: "あなたの番",
  assets: "素材待ち",
};

const WAIT_STYLE: Record<StatusWait, string> = {
  quota: "bg-amber-400/10 text-amber-200",
  person: "bg-cyan-400/10 text-cyan-200",
  assets: "bg-violet-400/10 text-violet-200",
};

const column = dataColumns<BookStatusRow>();

function phaseText(row: BookStatusRow): string {
  const phase = row.phase_label ?? row.phase ?? "―";
  if (row.alive) return `${phase}：動いている`;
  return row.desired === "running" ? `${phase}：動かしたいが止まっている` : `${phase}：止まっている`;
}

const BACKUP_STYLE: Record<BookStatusRow["backup"]["state"], string> = {
  none: "text-muted-foreground",
  ok: "text-slate-300",
  behind: "text-amber-200",
  error: "text-rose-300",
};

const COLUMNS = [
  column.accessor("title", {
    header: "本",
    cell: ({ row: { original: row } }) => (
      <Link {...bookLink(row.book_id)} className="font-medium text-slate-100 hover:underline">
        {row.title}
      </Link>
    ),
  }),
  column.display({
    id: "phase",
    header: "フェーズ",
    meta: { className: "text-[12.5px] text-slate-300" },
    cell: ({ row: { original: row } }) =>
      row.error ? <span className="text-rose-300">{row.error}</span> : phaseText(row),
  }),
  column.display({
    id: "place",
    header: "今の場所",
    meta: { className: "text-[12.5px]" },
    cell: ({ row: { original: row } }) =>
      row.alive ? (
        <Link
          {...tracesLink({ book: row.book_id, ...(row.place?.chapter_id ? { chapter: row.place.chapter_id } : {}) })}
          className="text-slate-200 hover:underline"
        >
          {placeText(row.place)}
        </Link>
      ) : (
        <span className="text-muted-foreground">―</span>
      ),
  }),
  column.display({
    id: "waits",
    header: "待ち",
    cell: ({ row: { original: row } }) =>
      row.waits.length === 0 ? (
        <span className="text-muted-foreground text-[12px]">なし</span>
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
    header: "脇に置いた章",
    meta: { align: "right", className: "font-mono tabular-nums" },
    cell: ({ row: { original: row } }) =>
      row.set_aside > 0 ? (
        <Link {...chaptersLink(row.book_id)} className="text-amber-200 hover:underline">
          {row.set_aside}
        </Link>
      ) : (
        <span className="text-muted-foreground">0</span>
      ),
  }),
  column.display({
    id: "yourTurn",
    header: "あなたの番",
    cell: ({ row: { original: row } }) =>
      row.your_turn.length === 0 ? (
        <span className="text-muted-foreground text-[12px]">なし</span>
      ) : (
        <ul className="space-y-0.5 text-[12.5px]">
          {row.your_turn.map((item) => {
            const target = yourTurnTarget(row.book_id, item.id);
            const text = item.count === null ? item.title : `${item.title}（${item.count} 件）`;
            return (
              <li key={item.id}>
                {target.link ? (
                  <Link {...target.link} className="text-cyan-200 hover:underline">
                    {text}
                  </Link>
                ) : (
                  <Link {...bookLink(row.book_id)} hash={target.anchor} className="text-cyan-200 hover:underline">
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
    header: "控え",
    meta: { className: "text-[12.5px]" },
    cell: ({ row: { original: row } }) => (
      <Link {...releasesLink(row.book_id)} className={`hover:underline ${BACKUP_STYLE[row.backup.state]}`}>
        {backupText(row.backup)}
        {row.backup.error && <span className="block text-[11px] text-rose-300/80">{row.backup.error}</span>}
      </Link>
    ),
  }),
  column.display({
    id: "publish",
    header: "公開",
    meta: { className: "text-[12.5px]" },
    cell: ({ row: { original: row } }) =>
      row.publish_slug === null ? (
        <span className="text-muted-foreground">公開用の名前なし</span>
      ) : (
        <Link {...releasesLink(row.book_id)} className="block text-slate-300 hover:underline">
          <span className="font-mono text-[11.5px] text-slate-400">{row.publish_slug}</span>
          <dl className="mt-0.5 space-y-0.5">
            {row.publish.map((item) => (
              <div key={item.target} className="flex gap-1.5">
                <dt className="text-muted-foreground">{item.label}</dt>
                <dd className={item.changes_since ? "text-amber-200" : undefined}>{publishText(item)}</dd>
              </div>
            ))}
          </dl>
        </Link>
      ),
  }),
];

const SELECT_CLASS = "border-input bg-background rounded-md border px-2 py-1.5 text-slate-100";

/**
 * 状態（全体の画面。#379、docs/design/ui.md 9 節）。全部の本を 1 行ずつ並べ、今どのエージェントが動き、
 * 何を待っているかを見張る。本の一覧（本を選んで始める場所）とは問いが違うので分ける。
 * 待ちの種類で絞り、URL に残す。
 */
export function StatusPage({ search }: { search: StatusSearch }) {
  const navigate = useNavigate();
  const { data, error } = useStatus(search.wait ? { wait: search.wait } : {});
  const update = (wait: StatusWait | undefined) =>
    void navigate({ to: "/status", search: wait ? { wait } : {}, replace: true });

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">{SHELL_LABELS.status}</h1>
        <p className="text-muted-foreground text-[13px]">
          全部の本の、今のフェーズと場所、待っているもの、あなたの番、控えと公開の状態です。行の本から本の概要へ、今の場所からその本のトレースへ移れます。
        </p>
      </div>
      <div className="flex flex-wrap items-end gap-3 text-[12.5px]">
        <label className="flex flex-col gap-1">
          <span className="text-muted-foreground">待ち</span>
          <select
            aria-label="待ち"
            value={search.wait ?? ""}
            onChange={(event) => update((event.target.value || undefined) as StatusWait | undefined)}
            className={SELECT_CLASS}
          >
            <option value="">すべて</option>
            {STATUS_WAITS.map((wait) => (
              <option key={wait} value={wait}>
                {WAIT_LABELS[wait]}
              </option>
            ))}
          </select>
        </label>
        {data && (
          <p className="text-muted-foreground pb-1.5" aria-live="polite">
            あなたの番は全部で {data.your_turn} つ
          </p>
        )}
      </div>
      {error && <p className="text-[12px] text-rose-400">{error}</p>}
      {data === null && !error ? (
        <div role="status" className="text-muted-foreground py-6 text-center text-[13px]">
          状態を読み込んでいます…
        </div>
      ) : (
        <DataTable
          label="本の状態"
          data={data?.items ?? []}
          columns={COLUMNS}
          getRowId={(row) => row.book_id}
          empty={
            search.wait
              ? "この待ちの本はありません。絞り込みを変えてください。"
              : "まだ本がありません。本の一覧から本を作ってください。"
          }
        />
      )}
    </div>
  );
}
