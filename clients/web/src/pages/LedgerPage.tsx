import { useTranslation } from "react-i18next";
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
const KINDS = ["用語", "定義", "数値", "バージョン", "名前", "命名の規則", "表記"]; // i18n-ignore

const FIELD =
  "w-full rounded-lg bg-inset px-3 py-1.5 text-[13px] text-foreground ring-1 ring-border placeholder:text-muted-foreground focus:ring-primary/50 focus:outline-none";
const BUTTON =
  "rounded-lg px-3 py-1.5 text-[12.5px] font-medium ring-1 ring-border text-foreground hover:bg-muted disabled:opacity-40";
const PRIMARY =
  "rounded-lg bg-primary/90 px-3 py-1.5 text-[12.5px] font-semibold text-primary-foreground hover:bg-primary disabled:opacity-40";

/** 「使ってはいけない言い方」を画面で書くときの区切り（読点・カンマ・改行）。 */
function splitPhrases(text: string): string[] {
  return text
    .split(/[\u3001,\n]/)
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
  const { t } = useTranslation();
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
        setNotice(t("ledger.replaced", { id: entry.id, value, count: result.revisions_added }));
        invalidate(queryKeys.revisions(bookId)); // 足した修正項目を一覧に出す
        done();
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
      } finally {
        setBusy(false);
      }
    },
    [bookId, store, invalidate, t],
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
          <h1 className="text-foreground text-[22px] font-semibold">{SECTION_LABELS.ledger}</h1>
          <p className="text-muted-foreground mt-1 text-[13px]">{t("ledger.about")}</p>
        </div>
        <div className="flex items-center gap-2">
          {state && (
            <span className="text-muted-foreground text-[12px]">
              {t("ledger.counts", {
                decided: state.counts.decided,
                candidate: state.counts.candidate,
                rejected: state.counts.rejected,
              })}
            </span>
          )}
          <button type="button" className={BUTTON} onClick={load} title={t("ledger.reload")}>
            <RefreshCw size={14} />
          </button>
        </div>
      </div>

      {error && <div className="bg-destructive/10 text-destructive rounded-xl px-4 py-2 text-[13px]">{error}</div>}
      {notice && <div className="bg-primary/10 text-primary rounded-xl px-4 py-2 text-[13px]">{notice}</div>}

      <LedgerCandidates bookId={bookId} />

      <div className="flex flex-wrap items-center gap-3">
        <input
          className={`${FIELD} max-w-sm`}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t("ledger.search")}
        />
        <label className="text-foreground flex cursor-pointer items-center gap-2 text-[12.5px]">
          <input
            type="checkbox"
            checked={showRejected}
            onChange={(event) => setShowRejected(event.target.checked)}
            className="accent-primary"
          />
          {t("ledger.showRejected")}
        </label>
      </div>

      {!state && !error && <div className="text-muted-foreground text-[13px]">{t("common.loading")}</div>}
      {state && groups.length === 0 && (
        <EmptyState title={query ? t("ledger.noMatch") : t("ledger.empty")}>{t("ledger.emptyHint")}</EmptyState>
      )}
      {groups.map((group) => (
        <section key={group.kind} data-ledger-kind={group.kind} className="space-y-2">
          <h2 className="text-foreground text-[13px] font-semibold">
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
  const { t } = useTranslation();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(entry.value);
  const [avoid, setAvoid] = useState(entry.avoid.join(t("ledger.phraseSeparator")));
  const reset = () => {
    setValue(entry.value);
    setAvoid(entry.avoid.join(t("ledger.phraseSeparator")));
    setEditing(false);
  };
  const decided = entry.status === "decided";

  return (
    <div data-ledger-entry={entry.id} className="glass rounded-2xl px-4 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-muted-foreground font-mono text-[12px]">{entry.id}</span>
        {!decided && <Pill tone="slate">{t("ledger.rejected")}</Pill>}
        <span className="text-foreground text-[13px]">{entry.subject}</span>
        <span className="text-muted-foreground text-[12px]">{t("ledger.decidedIn", { place: entry.decided_in })}</span>
        {decided && !editing && (
          <button type="button" className={`${BUTTON} ml-auto`} disabled={busy} onClick={() => setEditing(true)}>
            <span className="inline-flex items-center gap-1.5">
              <Replace size={13} /> {t("ledger.replace")}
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
            placeholder={t("ledger.newValue")}
          />
          <input
            className={FIELD}
            value={avoid}
            onChange={(event) => setAvoid(event.target.value)}
            placeholder={t("ledger.avoidPlaceholder")}
          />
          <p className="text-muted-foreground text-[12px]">{t("ledger.previousValue", { value: entry.value })}</p>
          <div className="flex justify-end gap-2">
            <button type="button" className={BUTTON} onClick={reset}>
              {t("ledger.cancel")}
            </button>
            <button type="submit" className={PRIMARY} disabled={busy || !value.trim() || value.trim() === entry.value}>
              {t("ledger.replaceSubmit")}
            </button>
          </div>
        </form>
      ) : (
        <div className="mt-1.5 space-y-0.5 text-[13px]">
          <div className="text-foreground text-[15px] font-semibold">{entry.value}</div>
          {entry.avoid.length > 0 && (
            <div className="text-muted-foreground">
              {t("ledger.avoidShown", { phrases: entry.avoid.join(t("ledger.phraseSeparator")) })}
            </div>
          )}
          <div className="text-muted-foreground text-[12px]">{t("ledger.basis", { basis: entry.basis })}</div>
          {entry.note && (
            <div className="text-muted-foreground text-[12px]">{t("ledger.note", { note: entry.note })}</div>
          )}
        </div>
      )}
    </div>
  );
}
