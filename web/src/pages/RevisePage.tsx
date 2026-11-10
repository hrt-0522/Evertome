import { ListPlus, RefreshCw, ScanSearch } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../api/client";
import type { BookSummary, RevisionItem, RevisionsState, RevisionStatus } from "../api/types";
import { LedgerCandidates } from "../components/LedgerCandidates";
import { REVISIONS_CHANGED } from "../components/layout/ChatPanel";
import { Pill } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { formatDateTime } from "../lib/format";

const STATUS_ORDER: RevisionStatus[] = ["candidate", "accepted", "fixing", "needs_human", "fixed", "declined"];
const STATUS_LABEL: Record<RevisionStatus, string> = {
  candidate: "候補",
  accepted: "採用",
  fixing: "直し中",
  fixed: "直した",
  needs_human: "要確認",
  declined: "見送り",
};
const STATUS_TONE: Record<RevisionStatus, "slate" | "cyan" | "lime" | "amber" | "rose" | "violet"> = {
  candidate: "violet",
  accepted: "cyan",
  fixing: "cyan",
  fixed: "lime",
  needs_human: "amber",
  declined: "slate",
};
// 人が押す操作の名前（移る先の状態ごと）
const ACTION_LABEL: Record<RevisionStatus, string> = {
  accepted: "採用する",
  declined: "見送る",
  candidate: "候補に戻す",
  fixing: "",
  fixed: "",
  needs_human: "",
};

type Filter = RevisionStatus | "open" | "all";
const FILTERS: { id: Filter; label: string }[] = [
  { id: "open", label: "対応が要るもの" },
  ...STATUS_ORDER.map((status) => ({ id: status as Filter, label: STATUS_LABEL[status] })),
  { id: "all", label: "すべて" },
];
const OPEN: RevisionStatus[] = ["candidate", "accepted", "fixing", "needs_human"];

const FIELD =
  "w-full rounded-lg bg-black/30 px-3 py-2 text-[13px] text-slate-100 ring-1 ring-white/10 placeholder:text-slate-600 focus:ring-cyan-400/50 focus:outline-none";
const BUTTON =
  "rounded-lg px-3 py-1.5 text-[12.5px] font-medium ring-1 ring-white/10 text-slate-200 hover:bg-white/5 disabled:opacity-40";
const PRIMARY =
  "rounded-lg bg-cyan-400/90 px-3.5 py-1.5 text-[13px] font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-40";

/** 修正：修正項目の一覧。候補を採用・見送り、手で足す、機械の検査から取り込む。
 *  採用した項目は、直すループ（グラフ revise）が 1 件ずつ直す。自動で直すがオンなら、
 *  画面のサーバーの見回りが、何も動いていないときに直すループを起こす。 */
export function RevisePage({ summary, reload }: { summary: BookSummary; reload: () => void }) {
  const bookId = summary.book.id;
  const [state, setState] = useState<RevisionsState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("open");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api
      .revisions(bookId)
      .then((value) => {
        setState(value);
        setError(null);
      })
      .catch((caught) => setError(String(caught)));
  }, [bookId]);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 5000);
    // チャット欄で案を修正項目にしたら、すぐ読み直す
    window.addEventListener(REVISIONS_CHANGED, load);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener(REVISIONS_CHANGED, load);
    };
  }, [load]);

  /** 操作を送り、返ってきた一覧に置き換える（失敗したら理由を出す）。 */
  const run = useCallback(
    async (operation: () => Promise<RevisionsState>, done?: (value: RevisionsState) => void) => {
      setBusy(true);
      try {
        const value = await operation();
        setState(value);
        setError(null);
        done?.(value);
        reload();
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
      } finally {
        setBusy(false);
      }
    },
    [reload],
  );

  const labels = useMemo(
    () => Object.fromEntries((state?.pages ?? []).map((page) => [page.id, page.label])),
    [state?.pages],
  );
  const shown = useMemo(() => {
    const items = [...(state?.items ?? [])].reverse(); // 新しい順
    if (filter === "all") return items;
    if (filter === "open") return items.filter((item) => OPEN.includes(item.status));
    return items.filter((item) => item.status === filter);
  }, [state?.items, filter]);

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[22px] font-semibold text-slate-50">修正</h1>
          <p className="mt-1 text-[13px] text-slate-400">
            あなたの指摘・読者のフィードバック・機械の検査を修正項目として並べます。読者と仕上げから届いたものは「候補」です。機械の検査で見つかったもの（台帳の決めごとからのずれ、出典の食い違い）は、採用済みで足されます。採用したものだけを、直すループが
            1 件ずつ直します（機械の検査と 2
            つの検査役に合格したら「直した」、直らなければ要確認にして原稿を元に戻します）。
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {state && (
            <label className="flex cursor-pointer items-center gap-2 text-[12.5px] text-slate-300">
              <input
                type="checkbox"
                checked={state.auto_revise}
                disabled={busy}
                onChange={(event) => run(() => api.setAutoRevise(bookId, event.target.checked))}
                className="accent-cyan-400"
              />
              採用したら自動で直す
            </label>
          )}
          <button
            type="button"
            className={BUTTON}
            disabled={busy}
            onClick={() =>
              run(
                () => api.importCheckRevisions(bookId),
                (value) =>
                  setNotice(
                    "added" in value && typeof value.added === "number"
                      ? `機械の検査から ${value.added} 件の修正項目を足しました（採用済み）。`
                      : null,
                  ),
              )
            }
          >
            <span className="inline-flex items-center gap-1.5">
              <ScanSearch size={14} /> 機械の検査から取り込む
            </span>
          </button>
          <button type="button" className={BUTTON} onClick={load} title="読み直す">
            <RefreshCw size={14} />
          </button>
        </div>
      </div>

      {error && <div className="rounded-xl bg-rose-500/10 px-4 py-2 text-[13px] text-rose-200">{error}</div>}
      {notice && <div className="rounded-xl bg-cyan-400/10 px-4 py-2 text-[13px] text-cyan-100">{notice}</div>}

      <LedgerCandidates bookId={bookId} />

      {state && (
        <AddForm
          pages={state.pages}
          busy={busy}
          onSubmit={(body, clear) => run(() => api.addRevision(bookId, body), clear)}
        />
      )}

      <div className="flex flex-wrap gap-1.5">
        {FILTERS.map((option) => {
          const count =
            option.id === "all"
              ? state?.items.length
              : option.id === "open"
                ? OPEN.reduce((total, status) => total + (state?.counts[status] ?? 0), 0)
                : state?.counts[option.id];
          return (
            <button
              key={option.id}
              type="button"
              onClick={() => setFilter(option.id)}
              className={`rounded-full px-3 py-1 text-[12px] ring-1 ${
                filter === option.id ? "bg-cyan-400/15 text-cyan-200 ring-cyan-400/40" : "text-slate-400 ring-white/10"
              }`}
            >
              {option.label} {count ?? 0}
            </button>
          );
        })}
      </div>

      {!state && !error && <div className="text-[13px] text-slate-500">読み込み中…</div>}
      {state && shown.length === 0 && (
        <EmptyState title="ここに出す修正項目はありません">
          上の欄から足すか、「機械の検査から取り込む」で修正項目を作れます。
        </EmptyState>
      )}
      <div className="space-y-3">
        {shown.map((item) => (
          <ItemCard
            key={item.id}
            item={item}
            labels={labels}
            busy={busy}
            onStatus={(status) => run(() => api.setRevisionStatus(bookId, item.id, status))}
            onEditRequest={(request) => run(() => api.editRevision(bookId, item.id, { request }))}
          />
        ))}
      </div>
    </div>
  );
}

function AddForm({
  pages,
  busy,
  onSubmit,
}: {
  pages: RevisionsState["pages"];
  busy: boolean;
  onSubmit: (body: { pages: string[]; location: string; problem: string; request: string }, clear: () => void) => void;
}) {
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);
  const [location, setLocation] = useState("");
  const [problem, setProblem] = useState("");
  const [request, setRequest] = useState("");
  const clear = () => {
    setSelected([]);
    setLocation("");
    setProblem("");
    setRequest("");
    setOpen(false);
  };
  const ready = selected.length > 0 && problem.trim().length > 0;

  if (!open) {
    return (
      <button type="button" className={BUTTON} onClick={() => setOpen(true)}>
        <span className="inline-flex items-center gap-1.5">
          <ListPlus size={14} /> 修正項目を足す
        </span>
      </button>
    );
  }
  return (
    <Card title="修正項目を足す（足したものは、はじめから採用になります）">
      <form
        className="space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (ready && !busy) onSubmit({ pages: selected, location, problem, request }, clear);
        }}
      >
        <div>
          <div className="mb-1 text-[12px] text-slate-400">直すページ（いくつ選んでもかまいません）</div>
          <div className="flex max-h-40 flex-wrap gap-1.5 overflow-y-auto">
            {pages.map((page) => {
              const on = selected.includes(page.id);
              return (
                <button
                  key={page.id}
                  type="button"
                  onClick={() =>
                    setSelected((previous) => (on ? previous.filter((id) => id !== page.id) : [...previous, page.id]))
                  }
                  className={`rounded-md px-2 py-1 text-[12px] ring-1 ${
                    on ? "bg-cyan-400/15 text-cyan-200 ring-cyan-400/40" : "text-slate-400 ring-white/10"
                  }`}
                >
                  {page.label}
                </button>
              );
            })}
          </div>
        </div>
        <input
          className={FIELD}
          value={location}
          onChange={(event) => setLocation(event.target.value)}
          placeholder="場所（節の番号や、気になった文。なくてもかまいません）"
        />
        <textarea
          className={`${FIELD} min-h-[64px]`}
          value={problem}
          onChange={(event) => setProblem(event.target.value)}
          placeholder="何が問題か"
        />
        <textarea
          className={`${FIELD} min-h-[48px]`}
          value={request}
          onChange={(event) => setRequest(event.target.value)}
          placeholder="どう直してほしいか（なくてもかまいません）"
        />
        <div className="flex justify-end gap-2">
          <button type="button" className={BUTTON} onClick={clear}>
            やめる
          </button>
          <button type="submit" className={PRIMARY} disabled={!ready || busy}>
            足す
          </button>
        </div>
      </form>
    </Card>
  );
}

function ItemCard({
  item,
  labels,
  busy,
  onStatus,
  onEditRequest,
}: {
  item: RevisionItem;
  labels: Record<string, string>;
  busy: boolean;
  onStatus: (status: RevisionStatus) => void;
  onEditRequest: (request: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [request, setRequest] = useState(item.request);
  const [showHistory, setShowHistory] = useState(false);
  const last = item.history.at(-1);

  return (
    <div className="glass rounded-2xl p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-[12px] text-slate-500">{item.id}</span>
        <Pill tone={STATUS_TONE[item.status]}>{item.status_label}</Pill>
        <span className="text-[12px] text-slate-400">{item.source_label}</span>
        <span className="text-[12px] text-slate-500">{formatDateTime(item.updated_at)}</span>
        <div className="ml-auto flex flex-wrap gap-1.5">
          {item.next_statuses.map((status) => (
            <button
              key={status}
              type="button"
              disabled={busy}
              onClick={() => onStatus(status)}
              className={status === "accepted" ? PRIMARY : BUTTON}
            >
              {item.status === "needs_human" && status === "accepted"
                ? "やり直す"
                : item.status === "fixed" && status === "accepted"
                  ? "もう一度直す"
                  : ACTION_LABEL[status]}
            </button>
          ))}
        </div>
      </div>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {item.pages.map((page) => (
          <span key={page} className="rounded-md bg-white/5 px-2 py-0.5 text-[12px] text-slate-300">
            {labels[page] ?? page}
          </span>
        ))}
        {item.location && <span className="text-[12px] text-slate-400">　{item.location}</span>}
      </div>
      <div className="mt-2 text-[13.5px] leading-relaxed whitespace-pre-wrap text-slate-100">
        {item.quoted ? (
          <blockquote className="border-l-2 border-violet-400/50 pl-3 text-slate-200">
            <div className="mb-0.5 text-[11px] text-slate-500">読者の文（そのまま）</div>
            {item.problem}
          </blockquote>
        ) : (
          item.problem
        )}
      </div>
      <div className="mt-2 text-[13px] text-slate-300">
        {editing ? (
          <div className="space-y-2">
            <textarea
              className={`${FIELD} min-h-[48px]`}
              value={request}
              onChange={(event) => setRequest(event.target.value)}
              placeholder="どう直してほしいか"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                className={BUTTON}
                onClick={() => {
                  setRequest(item.request);
                  setEditing(false);
                }}
              >
                やめる
              </button>
              <button
                type="button"
                className={PRIMARY}
                disabled={busy}
                onClick={() => {
                  onEditRequest(request);
                  setEditing(false);
                }}
              >
                保存
              </button>
            </div>
          </div>
        ) : (
          <div className="flex items-start gap-2">
            <span className="shrink-0 text-slate-500">直し方：</span>
            <span className="flex-1 whitespace-pre-wrap">{item.request || "（まだ書いていません）"}</span>
            {item.editable && (
              <button
                type="button"
                className="text-[12px] text-cyan-300 hover:underline"
                onClick={() => setEditing(true)}
              >
                書き直す
              </button>
            )}
          </div>
        )}
      </div>
      {last && (
        <button
          type="button"
          className="mt-2 text-[11.5px] text-slate-500 hover:text-slate-300"
          onClick={() => setShowHistory((value) => !value)}
        >
          {showHistory ? "経過を閉じる" : `経過：${last.event}${last.note ? `（${last.note}）` : ""}`}
        </button>
      )}
      {showHistory && (
        <ul className="mt-1 space-y-0.5 text-[12px] text-slate-400">
          {item.history.map((entry, index) => (
            <li key={index}>
              {formatDateTime(entry.time)}　{entry.event}
              {entry.note ? `：${entry.note}` : ""}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
