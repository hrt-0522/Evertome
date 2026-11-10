import { BookCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { LedgerEntry, LedgerState } from "../api/types";
import { Pill } from "./ui/Badge";
import { Card } from "./ui/Card";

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

/** 決めごと台帳の候補：仕上げと修正から来た決めごと。人が承認するまで、機械の検査も役も使わない。
 *  承認すると決定になり、以後のすべてのフェーズで守られる。広すぎる「使ってはいけない言い方」は、
 *  承認の前に削る。候補がなければ何も出さない。 */
export function LedgerCandidates({ bookId }: { bookId: string }) {
  const [state, setState] = useState<LedgerState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api
      .ledger(bookId)
      .then((value) => {
        setState(value);
        setError(null);
      })
      .catch((caught) => setError(String(caught)));
  }, [bookId]);

  useEffect(() => {
    load();
  }, [load]);

  const run = useCallback(async (operation: () => Promise<LedgerState>) => {
    setBusy(true);
    try {
      setState(await operation());
      setError(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  }, []);

  const candidates = (state?.entries ?? []).filter((entry) => entry.status === "candidate");
  if (!state || (candidates.length === 0 && !error)) return null;

  return (
    <Card
      title={
        <span className="inline-flex items-center gap-2">
          <BookCheck size={14} /> 決めごと台帳の候補 {candidates.length} 件
        </span>
      }
    >
      <p className="mb-3 text-[12.5px] text-slate-400">
        仕上げと修正で見つかった「本全体でぶれてはいけないこと」です。承認するまで、機械の検査も役も使いません。承認すると決定になり、以後のすべてのフェーズで守られます（いま決定
        {state.counts.decided} 件、却下 {state.counts.rejected}{" "}
        件）。「使ってはいけない言い方」は本文から文字列で探すので、普通の言葉としても使う語が入っていたら、削ってから承認してください。
      </p>
      {error && <div className="mb-3 rounded-xl bg-rose-500/10 px-4 py-2 text-[13px] text-rose-200">{error}</div>}
      <ul className="space-y-2">
        {candidates.map((entry) => (
          <CandidateRow
            key={entry.id}
            entry={entry}
            busy={busy}
            onApprove={() => run(() => api.approveLedgerEntry(bookId, entry.id))}
            onReject={() => run(() => api.rejectLedgerEntry(bookId, entry.id))}
            onEdit={(body) => run(() => api.editLedgerEntry(bookId, entry.id, body))}
          />
        ))}
      </ul>
    </Card>
  );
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
  onApprove: () => void;
  onReject: () => void;
  onEdit: (body: { value: string; avoid: string[] }) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(entry.value);
  const [avoid, setAvoid] = useState(entry.avoid.join("、"));

  return (
    <li className="rounded-xl bg-white/[0.03] px-3 py-2.5 ring-1 ring-white/5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 flex-1 text-[13px]">
          <div className="flex flex-wrap items-center gap-2">
            <Pill tone="violet">{entry.kind}</Pill>
            <span className="font-medium text-slate-100">{entry.subject}</span>
            <span className="text-[11.5px] text-slate-500">
              {entry.id}・{entry.decided_in}
            </span>
          </div>
          {editing ? (
            <div className="mt-2 space-y-2">
              <label className="block text-[12px] text-slate-400">
                正しい値
                <input className={FIELD} value={value} onChange={(event) => setValue(event.target.value)} />
              </label>
              <label className="block text-[12px] text-slate-400">
                使ってはいけない言い方（読点で区切る。空にすると、機械の検査では探さない）
                <input className={FIELD} value={avoid} onChange={(event) => setAvoid(event.target.value)} />
              </label>
            </div>
          ) : (
            <div className="mt-1 space-y-0.5 text-slate-300">
              <div>正しい値：{entry.value}</div>
              <div>使ってはいけない言い方：{entry.avoid.length ? entry.avoid.join("、") : "—"}</div>
              {entry.basis && <div className="text-[12px] text-slate-500">根拠：{entry.basis}</div>}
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
                保存
              </button>
              <button
                type="button"
                className={BUTTON}
                onClick={() => {
                  setValue(entry.value);
                  setAvoid(entry.avoid.join("、"));
                  setEditing(false);
                }}
              >
                やめる
              </button>
            </>
          ) : (
            <>
              <button type="button" className={PRIMARY} disabled={busy} onClick={onApprove}>
                承認する
              </button>
              <button type="button" className={BUTTON} disabled={busy} onClick={() => setEditing(true)}>
                書き換える
              </button>
              <button type="button" className={BUTTON} disabled={busy} onClick={onReject}>
                却下する
              </button>
            </>
          )}
        </div>
      </div>
    </li>
  );
}
