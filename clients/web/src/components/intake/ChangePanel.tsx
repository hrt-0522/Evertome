import { useTranslation } from "react-i18next";
import { Loader2, RotateCcw, Scissors } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import type { RequirementsChange } from "../../api/models";

const BUTTON =
  "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-[12.5px] font-medium ring-1 ring-border text-foreground hover:bg-muted disabled:opacity-40";
const PRIMARY =
  "inline-flex items-center gap-1.5 rounded-lg bg-primary/90 px-3 py-1.5 text-[12.5px] font-semibold text-primary-foreground hover:bg-primary disabled:opacity-40";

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
      className="bg-warning/[0.06] ring-warning/25 mx-auto max-w-3xl rounded-2xl px-5 py-4 text-[13px] ring-1"
    >
      <h2 className="text-warning text-[14px] font-semibold">
        {t("change.title", { previous: change.previous, version: change.version })}
      </h2>
      {change.status === "assessing" && (
        <p className="text-foreground mt-2 inline-flex items-center gap-2">
          <Loader2 size={14} className="animate-spin" /> {t("change.assessing")}
        </p>
      )}
      {change.status === "applying" && (
        <p className="text-foreground mt-2 inline-flex items-center gap-2">
          <Loader2 size={14} className="animate-spin" /> {t("change.applying")}
        </p>
      )}
      {change.status === "failed" && (
        <p className="text-destructive mt-2">{t("change.failed", { error: change.error })}</p>
      )}
      {change.status === "apply_failed" && (
        <p className="text-destructive mt-2">{t("change.applyFailed", { error: change.error })}</p>
      )}
      {report && (
        <div className="text-foreground mt-2 space-y-2">
          <p>
            {t("change.recommended")}
            <b>{change.scope === "partial" ? t("change.partial") : t("change.whole")}</b>
            {t("overview.period")}
            {change.reason}
          </p>
          {(change.rewrite?.length ?? 0) > 0 && (
            <div>
              <div className="text-muted-foreground text-[12px]">{t("change.rewrite")}</div>
              <ul className="ml-4 list-disc">
                {change.rewrite?.map((entry) => (
                  <li key={entry.chapter_id}>{t("change.entry", { title: entry.chapter_id, reason: entry.reason })}</li>
                ))}
              </ul>
            </div>
          )}
          {(change.new_chapters?.length ?? 0) > 0 && (
            <div>
              <div className="text-muted-foreground text-[12px]">{t("change.newChapters")}</div>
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
              <div className="text-muted-foreground text-[12px]">{t("change.other")}</div>
              <ul className="ml-4 list-disc">
                {change.other?.map((text) => (
                  <li key={text}>{text}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
      {change.decision === "whole" && <p className="text-foreground mt-3">{t("change.choseWhole")}</p>}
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
      {error && <p className="text-destructive mt-2">{error}</p>}
    </section>
  );
}
