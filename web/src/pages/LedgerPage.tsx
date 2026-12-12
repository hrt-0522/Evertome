import { RefreshCw, Replace } from "lucide-react";
import { useCallback, useMemo, useState } from "react";
import { api } from "../api/client";
import { useInvalidate, useLedger, useStore } from "../api/hooks";
import type { LedgerEntry } from "../api/models";
import { queryKeys } from "../api/queries";
import { LedgerCandidates } from "../components/LedgerCandidates";
import { Pill } from "../components/ui/StatusBadge";
import { EmptyState } from "../components/ui/EmptyState";
import { SECTION_LABELS } from "../lib/router";

// 種類の並び（domain/ledger.py の LedgerKind と同じ）
const KINDS = ["用語", "定義", "数値", "バージョン", "名前", "命名の規則", "表記"];

const FIELD =
  "w-full rounded-lg bg-black/30 px-3 py-1.5 text-[13px] text-slate-100 ring-1 ring-white/10 placeholder:text-slate-600 focus:ring-cyan-400/50 focus:outline-none";
const BUTTON =
  "rounded-lg px-3 py-1.5 text-[12.5px] font-medium ring-1 ring-white/10 text-slate-200 hover:bg-white/5 disabled:opacity-40";
const PRIMARY =
  "rounded-lg bg-cyan-400/90 px-3 py-1.5 text-[12.5px] font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-40";

/** 「使ってはいけない言い方」を画面で書くときの区切り（読点・カンマ・改行）。 */
function splitPhrases(text: string): string[] {
  return text
    .split(/[、,\n]/)
    .map((phrase) => phrase.trim())
    .filter(Boolean);
}

function matches(entry: LedgerEntry, query: string): boolean {
  if (!query) return true;
  const needle = query.toLowerCase();
  return [entry.subject, entry.value, ...entry.avoid].some((text) => text.toLowerCase().includes(needle));
}

/** 決めごと台帳：本全体でぶれてはいけないこと（決定）を種類ごとに見る。
 *  値を差し替えると、前の値を「使ってはいけない言い方」にし、本文をそろえる修正項目（採用）を足す（#58）。 */
export function LedgerPage({ bookId }: { bookId: string }) {
  const { data: state, error: loadError, reload: load } = useLedger(bookId);
  const store = useStore();
  const invalidate = useInvalidate();
  const [actionError, setError] = useState<string | null>(null);
  const error = actionError ?? loadError;
  const [notice, setNotice] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [showRejected, setShowRejected] = useState(false);
  const [busy, setBusy] = useState(false);

  const replace = useCallback(
    async (entry: LedgerEntry, value: string, avoid: string[], done: () => void) => {
      setBusy(true);
      try {
        const result = await api.replaceLedgerValue(bookId, entry, { value, avoid });
        store(queryKeys.ledger(bookId), { entries: result.entries, counts: result.counts });
        setError(null);
        setNotice(
          `${entry.id} の値を「${value}」に差し替えました。本文をそろえる修正項目を ${result.revisions_added} 件足しました（採用。直すループが直します）。`,
        );
        invalidate(queryKeys.revisions(bookId)); // 足した修正項目を一覧に出す
        done();
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
      } finally {
        setBusy(false);
      }
    },
    [bookId, store, invalidate],
  );

  const groups = useMemo(() => {
    const shown = (state?.entries ?? []).filter(
      (entry) => (entry.status === "decided" || (showRejected && entry.status === "rejected")) && matches(entry, query),
    );
    const kinds = [...KINDS, ...shown.map((entry) => entry.kind).filter((kind) => !KINDS.includes(kind))];
    return [...new Set(kinds)]
      .map((kind) => ({ kind, entries: shown.filter((entry) => entry.kind === kind) }))
      .filter((group) => group.entries.length > 0);
  }, [state?.entries, query, showRejected]);

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[22px] font-semibold text-slate-50">{SECTION_LABELS.ledger}</h1>
          <p className="mt-1 text-[13px] text-slate-400">
            本全体でぶれてはいけないこと（用語・定義・数値・バージョン・名前など）の一覧です。決定は、執筆・仕上げ・修正のすべての役と機械の検査が守ります。値を変えたいときは「値を差し替える」を押します。前の値は「使ってはいけない言い方」になり、本文をそろえる修正項目が採用で足されます。
          </p>
        </div>
        <div className="flex items-center gap-2">
          {state && (
            <span className="text-muted-foreground text-[12px]">
              決定 {state.counts.decided}・候補 {state.counts.candidate}・却下 {state.counts.rejected}
            </span>
          )}
          <button type="button" className={BUTTON} onClick={load} title="読み直す">
            <RefreshCw size={14} />
          </button>
        </div>
      </div>

      {error && <div className="rounded-xl bg-rose-500/10 px-4 py-2 text-[13px] text-rose-200">{error}</div>}
      {notice && <div className="rounded-xl bg-cyan-400/10 px-4 py-2 text-[13px] text-cyan-100">{notice}</div>}

      <LedgerCandidates bookId={bookId} />

      <div className="flex flex-wrap items-center gap-3">
        <input
          className={`${FIELD} max-w-sm`}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="決めごと・値で探す"
        />
        <label className="flex cursor-pointer items-center gap-2 text-[12.5px] text-slate-300">
          <input
            type="checkbox"
            checked={showRejected}
            onChange={(event) => setShowRejected(event.target.checked)}
            className="accent-cyan-400"
          />
          却下も見る
        </label>
      </div>

      {!state && !error && <div className="text-muted-foreground text-[13px]">読み込み中…</div>}
      {state && groups.length === 0 && (
        <EmptyState title={query ? "合う決めごとはありません" : "決まった決めごとはまだありません"}>
          計画と執筆で決めたことが、ここに入ります。
        </EmptyState>
      )}
      {groups.map((group) => (
        <section key={group.kind} data-ledger-kind={group.kind} className="space-y-2">
          <h2 className="text-[13px] font-semibold text-slate-300">
            {group.kind} <span className="text-muted-foreground font-normal">{group.entries.length}</span>
          </h2>
          <div className="space-y-2">
            {group.entries.map((entry) => (
              <EntryCard key={entry.id} entry={entry} busy={busy} onReplace={replace} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function EntryCard({
  entry,
  busy,
  onReplace,
}: {
  entry: LedgerEntry;
  busy: boolean;
  onReplace: (entry: LedgerEntry, value: string, avoid: string[], done: () => void) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(entry.value);
  const [avoid, setAvoid] = useState(entry.avoid.join("、"));
  const reset = () => {
    setValue(entry.value);
    setAvoid(entry.avoid.join("、"));
    setEditing(false);
  };
  const decided = entry.status === "decided";

  return (
    <div data-ledger-entry={entry.id} className="glass rounded-2xl px-4 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-muted-foreground font-mono text-[12px]">{entry.id}</span>
        {!decided && <Pill tone="slate">却下</Pill>}
        <span className="text-[13px] text-slate-300">{entry.subject}</span>
        <span className="text-muted-foreground text-[12px]">決めた場所：{entry.decided_in}</span>
        {decided && !editing && (
          <button type="button" className={`${BUTTON} ml-auto`} disabled={busy} onClick={() => setEditing(true)}>
            <span className="inline-flex items-center gap-1.5">
              <Replace size={13} /> 値を差し替える
            </span>
          </button>
        )}
      </div>
      {editing ? (
        <form
          className="mt-2 space-y-2"
          onSubmit={(event) => {
            event.preventDefault();
            if (value.trim() && !busy) onReplace(entry, value.trim(), splitPhrases(avoid), () => setEditing(false));
          }}
        >
          <input
            className={FIELD}
            value={value}
            onChange={(event) => setValue(event.target.value)}
            placeholder="新しい値"
          />
          <input
            className={FIELD}
            value={avoid}
            onChange={(event) => setAvoid(event.target.value)}
            placeholder="使ってはいけない言い方（読点で区切る。前の値は自動で足します）"
          />
          <p className="text-muted-foreground text-[12px]">
            前の値「{entry.value}
            」は、使ってはいけない言い方に足します（新しい値の中に入っているときは足さず、前の値のままの章に、そろえる修正項目を
            1 件足します）。
          </p>
          <div className="flex justify-end gap-2">
            <button type="button" className={BUTTON} onClick={reset}>
              やめる
            </button>
            <button type="submit" className={PRIMARY} disabled={busy || !value.trim() || value.trim() === entry.value}>
              差し替えて本文をそろえる
            </button>
          </div>
        </form>
      ) : (
        <div className="mt-1.5 space-y-0.5 text-[13px]">
          <div className="text-[15px] font-semibold text-slate-50">{entry.value}</div>
          {entry.avoid.length > 0 && (
            <div className="text-slate-400">使ってはいけない言い方：{entry.avoid.join("、")}</div>
          )}
          <div className="text-muted-foreground text-[12px]">根拠：{entry.basis}</div>
          {entry.note && <div className="text-muted-foreground text-[12px]">メモ：{entry.note}</div>}
        </div>
      )}
    </div>
  );
}
