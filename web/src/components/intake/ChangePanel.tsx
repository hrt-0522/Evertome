import { useTranslation } from "react-i18next";
import { Loader2, RotateCcw, Scissors } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import type { RequirementsChange } from "../../api/models";

const BUTTON =
  "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[12.5px] font-medium ring-1 ring-white/10 text-slate-200 hover:bg-white/5 disabled:opacity-40";
const PRIMARY =
  "inline-flex items-center gap-1.5 rounded-lg bg-cyan-400/90 px-3 py-1.5 text-[12.5px] font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-40";

/** 要件書の変更の影響（#62）。設計書がある本で新しいバージョンを確定すると、見積もり役が影響を見積もる。
 *  人が「一部を直す」か「計画からやり直す」かを選ぶまで、ループは計画に戻らない。 */
export function ChangePanel({
  bookId,
  change,
  onChanged,
}: {
  bookId: string;
  change: RequirementsChange;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async (operation: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await operation();
      onChanged();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  };
  const working = change.status === "assessing" || change.status === "applying";
  const canPartial = change.status === "assessed" || change.status === "apply_failed";
  const recommended = change.scope === "partial" ? "partial" : "whole";
  const report = change.status !== "failed" && change.status !== "assessing";

  return (
    <section
      data-requirements-change={change.version}
      className="mx-auto max-w-3xl rounded-2xl bg-amber-400/[0.06] px-5 py-4 text-[13px] ring-1 ring-amber-400/25"
    >
      <h2 className="text-[14px] font-semibold text-amber-100">
        {t("change.title", { previous: change.previous, version: change.version })}
      </h2>
      {change.status === "assessing" && (
        <p className="mt-2 inline-flex items-center gap-2 text-slate-300">
          <Loader2 size={14} className="animate-spin" /> {t("change.assessing")}
        </p>
      )}
      {change.status === "applying" && (
        <p className="mt-2 inline-flex items-center gap-2 text-slate-300">
          <Loader2 size={14} className="animate-spin" /> {t("change.applying")}
        </p>
      )}
      {change.status === "failed" && (
        <p className="mt-2 text-rose-200">{t("change.failed", { error: change.error })}</p>
      )}
      {change.status === "apply_failed" && (
        <p className="mt-2 text-rose-200">{t("change.applyFailed", { error: change.error })}</p>
      )}
      {report && (
        <div className="mt-2 space-y-2 text-slate-200">
          <p>
            {t("change.recommended")}
            <b>{change.scope === "partial" ? t("change.partial") : t("change.whole")}</b>
            {t("overview.period")}
            {change.reason}
          </p>
          {(change.rewrite?.length ?? 0) > 0 && (
            <div>
              <div className="text-[12px] text-slate-400">{t("change.rewrite")}</div>
              <ul className="ml-4 list-disc">
                {change.rewrite?.map((entry) => (
                  <li key={entry.chapter_id}>{t("change.entry", { title: entry.chapter_id, reason: entry.reason })}</li>
                ))}
              </ul>
            </div>
          )}
          {(change.new_chapters?.length ?? 0) > 0 && (
            <div>
              <div className="text-[12px] text-slate-400">{t("change.newChapters")}</div>
              <ul className="ml-4 list-disc">
                {change.new_chapters?.map((entry) => (
                  <li key={entry.title}>
                    {entry.after
                      ? t("change.after", { title: entry.title, after: entry.after, reason: entry.reason })
                      : t("change.head", { title: entry.title, part: entry.part_id, reason: entry.reason })}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {(change.other?.length ?? 0) > 0 && (
            <div>
              <div className="text-[12px] text-slate-400">{t("change.other")}</div>
              <ul className="ml-4 list-disc">
                {change.other?.map((text) => (
                  <li key={text}>{text}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
      {change.decision === "whole" && <p className="mt-3 text-slate-300">{t("change.choseWhole")}</p>}
      {!working && change.decision !== "whole" && (change.decision === "" || change.status === "apply_failed") && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {canPartial && (
            <button
              type="button"
              className={recommended === "partial" ? PRIMARY : BUTTON}
              disabled={busy}
              onClick={() => run(() => api.decideChange(bookId, "partial"))}
              title={t("change.partialHint")}
            >
              <Scissors size={13} /> {t("change.partial")}
            </button>
          )}
          <button
            type="button"
            className={!canPartial || recommended === "whole" ? PRIMARY : BUTTON}
            disabled={busy}
            onClick={() => run(() => api.decideChange(bookId, "whole"))}
          >
            <RotateCcw size={13} /> {t("change.whole")}
          </button>
          {change.status === "failed" && (
            <button
              type="button"
              className={BUTTON}
              disabled={busy}
              onClick={() => run(() => api.assessChange(bookId))}
            >
              {t("change.reassess")}
            </button>
          )}
          <span className="text-muted-foreground text-[12px]">{t("change.untilChosen")}</span>
        </div>
      )}
      {error && <p className="mt-2 text-rose-200">{error}</p>}
    </section>
  );
}
