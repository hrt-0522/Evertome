import { useTranslation } from "react-i18next";
import { i18n } from "../i18n";
import { BookCheck } from "lucide-react";
import { useCallback, useState } from "react";
import { api, type LedgerBulkResult, type LedgerState } from "../api/client";
import { useAwaitJob, useInvalidate, useLedger, useStore } from "../api/hooks";
import type { LedgerEntry } from "../api/models";
import { queryKeys } from "../api/queries";
import { Pill } from "./ui/StatusBadge";
import { Panel } from "./ui/Panel";

const FIELD =
  "w-full rounded-lg bg-black/30 px-3 py-1.5 text-[13px] text-slate-100 ring-1 ring-white/10 placeholder:text-slate-600 focus:ring-cyan-400/50 focus:outline-none";
const BUTTON =
  "rounded-lg px-3 py-1.5 text-[12.5px] font-medium ring-1 ring-white/10 text-slate-200 hover:bg-white/5 disabled:opacity-40";
const PRIMARY =
  "rounded-lg bg-cyan-400/90 px-3 py-1.5 text-[12.5px] font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-40";

/** 「使ってはいけない言い方」を画面で書くときの区切り（読点・カンマ・改行）。 */
function splitPhrases(text: string): string[] {
  return text
    .split(/[\u3001,\n]/)
    .map((phrase) => phrase.trim())
    .filter(Boolean);
}

/** 決めごと台帳の候補：仕上げと修正から来た決めごとのうち、自動の振り分け（docs/design/decision-ledger.md）で
 *  人に聞くことにしたもの。本の多数派に合うものは自動で承認され、重複・正反対は自動で却下される。
 *  承認すると決定になり、以後のすべてのフェーズで守られる。本文がずれていれば、直す修正項目（採用済み）が
 *  修正の一覧に足される。候補がなければ何も出さない。 */
export function LedgerCandidates({ bookId }: { bookId: string }) {
  const { t } = useTranslation();
  const ledger = useLedger(bookId);
  const state = ledger.data;
  const store = useStore();
  const invalidate = useInvalidate();
  const [actionError, setError] = useState<string | null>(null);
  const error = actionError ?? ledger.error;
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const run = useCallback(
    async (operation: () => Promise<LedgerState | LedgerBulkResult>) => {
      setBusy(true);
      try {
        const value = await operation();
        store(queryKeys.ledger(bookId), { entries: value.entries, counts: value.counts });
        setError(null);
        setNotice(bulkNotice(value));
        // 承認すると、本文を直す修正項目が足されることがある
        invalidate(queryKeys.revisions(bookId));
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : String(caught));
      } finally {
        setBusy(false);
      }
    },
    [bookId, store, invalidate],
  );
  const awaitJob = useAwaitJob();

  // 振り分け直すのは仕事（202）。終わるまで待ち、報告（仕事の summary）を出す（#269）
  const triage = async () => {
    setBusy(true);
    try {
      const job = await awaitJob(await api.triageLedger(bookId));
      setError(null);
      setNotice(job.summary);
      invalidate(queryKeys.ledger(bookId));
      invalidate(queryKeys.revisions(bookId));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  };

  const candidates = (state?.entries ?? []).filter((entry) => entry.status === "candidate");
  if (!state || (candidates.length === 0 && !error && !notice)) return null;

  return (
    <Panel
      title={
        <span className="inline-flex items-center gap-2">
          <BookCheck size={14} /> {t("ledger.candidates", { count: candidates.length })}
        </span>
      }
    >
      <p className="mb-3 text-[12.5px] text-slate-400">
        {t("ledger.candidatesAbout", { decided: state.counts.decided, rejected: state.counts.rejected })}
      </p>
      {candidates.length > 0 && (
        <div className="mb-3 flex flex-wrap gap-1.5">
          <button
            type="button"
            className={PRIMARY}
            disabled={busy}
            onClick={() => run(() => api.approveAllLedgerEntries(bookId))}
          >
            {t("ledger.approveAll", { count: candidates.length })}
          </button>
          <button type="button" className={BUTTON} disabled={busy} onClick={() => void triage()}>
            {t("ledger.retriage")}
          </button>
        </div>
      )}
      {notice && <div className="mb-3 rounded-xl bg-cyan-400/10 px-4 py-2 text-[13px] text-cyan-100">{notice}</div>}
      {error && <div className="mb-3 rounded-xl bg-rose-500/10 px-4 py-2 text-[13px] text-rose-200">{error}</div>}
      <ul className="space-y-2">
        {candidates.map((entry) => (
          <CandidateRow
            key={entry.id}
            entry={entry}
            busy={busy}
            onApprove={(replace) => run(() => api.approveLedgerEntry(bookId, entry, replace))}
            onReject={() => run(() => api.rejectLedgerEntry(bookId, entry))}
            onEdit={(body) => run(() => api.editLedgerEntry(bookId, entry, body))}
          />
        ))}
      </ul>
    </Panel>
  );
}

/** まとめて承認の結果を、1 行の知らせにする。1 件ずつの操作なら何も出さない。 */
function bulkNotice(value: LedgerState | LedgerBulkResult): string | null {
  if (!("revisions_added" in value)) return null;
  const parts: string[] = [];
  parts.push(i18n.t("ledger.bulkApproved", { count: value.approved }));
  if (value.held) parts.push(i18n.t("ledger.bulkHeld", { count: value.held }));
  parts.push(i18n.t("ledger.bulkRevisions", { count: value.revisions_added }));
  return parts.join(i18n.t("ledger.sentenceSeparator")) + i18n.t("overview.period");
}

function CandidateRow({
  entry,
  busy,
  onApprove,
  onReject,
  onEdit,
}: {
  entry: LedgerEntry;
  busy: boolean;
  onApprove: (replace: boolean) => void;
  onReject: () => void;
  onEdit: (body: { value: string; avoid: string[] }) => void;
}) {
  const { t } = useTranslation();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(entry.value);
  const [avoid, setAvoid] = useState(entry.avoid.join(t("ledger.phraseSeparator")));

  return (
    <li className="rounded-xl bg-white/[0.03] px-3 py-2.5 ring-1 ring-white/5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 flex-1 text-[13px]">
          <div className="flex flex-wrap items-center gap-2">
            <Pill tone="violet">{entry.kind}</Pill>
            <span className="font-medium text-slate-100">{entry.subject}</span>
            <span className="text-muted-foreground text-[11.5px]">
              {t("ledger.idAndPlace", { id: entry.id, place: entry.decided_in })}
            </span>
          </div>
          {editing ? (
            <div className="mt-2 space-y-2">
              <label className="block text-[12px] text-slate-400">
                {t("ledger.value")}
                <input className={FIELD} value={value} onChange={(event) => setValue(event.target.value)} />
              </label>
              <label className="block text-[12px] text-slate-400">
                {t("ledger.avoidEdit")}
                <input className={FIELD} value={avoid} onChange={(event) => setAvoid(event.target.value)} />
              </label>
            </div>
          ) : (
            <div className="mt-1 space-y-0.5 text-slate-300">
              <div>{t("ledger.valueShown", { value: entry.value })}</div>
              <div>
                {t("ledger.avoidShown", {
                  phrases: entry.avoid.length ? entry.avoid.join(t("ledger.phraseSeparator")) : "—",
                })}
              </div>
              {entry.basis && (
                <div className="text-muted-foreground text-[12px]">{t("ledger.basis", { basis: entry.basis })}</div>
              )}
              {(entry.conflicts ?? []).map((conflict) => (
                <div key={conflict.id} className="rounded-lg bg-rose-500/10 px-2 py-1 text-[12px] text-rose-100">
                  {t("ledger.conflict", {
                    id: conflict.id,
                    subject: conflict.subject,
                    value: conflict.value,
                    reason: conflict.reason,
                  })}
                </div>
              ))}
              {entry.note && !(entry.conflicts ?? []).length && (
                <div className="rounded-lg bg-amber-400/10 px-2 py-1 text-[12px] text-amber-100">{entry.note}</div>
              )}
            </div>
          )}
        </div>
        <div className="flex flex-wrap gap-1.5">
          {editing ? (
            <>
              <button
                type="button"
                className={PRIMARY}
                disabled={busy || !value.trim()}
                onClick={() => {
                  onEdit({ value, avoid: splitPhrases(avoid) });
                  setEditing(false);
                }}
              >
                {t("ledger.save")}
              </button>
              <button
                type="button"
                className={BUTTON}
                onClick={() => {
                  setValue(entry.value);
                  setAvoid(entry.avoid.join(t("ledger.phraseSeparator")));
                  setEditing(false);
                }}
              >
                {t("ledger.cancel")}
              </button>
            </>
          ) : (
            <>
              {(entry.conflicts ?? []).length > 0 ? (
                <button
                  type="button"
                  className={PRIMARY}
                  disabled={busy}
                  onClick={() => onApprove(true)}
                  title={t("ledger.replaceTitle")}
                >
                  {t("ledger.replaceApprove")}
                </button>
              ) : (
                <button type="button" className={PRIMARY} disabled={busy} onClick={() => onApprove(false)}>
                  {t("ledger.approve")}
                </button>
              )}
              <button type="button" className={BUTTON} disabled={busy} onClick={() => setEditing(true)}>
                {t("ledger.edit")}
              </button>
              <button type="button" className={BUTTON} disabled={busy} onClick={onReject}>
                {t("ledger.reject")}
              </button>
            </>
          )}
        </div>
      </div>
    </li>
  );
}
