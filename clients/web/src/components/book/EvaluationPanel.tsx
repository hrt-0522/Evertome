import { useTranslation } from "react-i18next";
import { i18n } from "../../i18n";
import { ClipboardCheck } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import { useEvaluations } from "../../api/hooks";
import type { Book, EvaluationRun, PublishTarget } from "../../api/models";
import { formatDateTime } from "../../lib/format";

const errorText = (caught: unknown) => (caught instanceof Error ? caught.message : String(caught));

const QUIET_BUTTON =
  "rounded-lg border border-white/10 px-3 py-1.5 text-[12.5px] text-slate-300 hover:bg-white/5 disabled:opacity-50";

const CRITERIA = new Set(["citation_density", "section_structure", "sentence_length", "accuracy", "clarity", "flow"]);
type CriterionId = "citation_density" | "section_structure" | "sentence_length" | "accuracy" | "clarity" | "flow";
const LABELS = new Set(["pass", "fail", "needs_human"]);

function criterionLabel(name: string): string {
  return CRITERIA.has(name) ? i18n.t(`evaluation.criterion.${name as CriterionId}`) : name;
}

function scoreLabel(label: string): string {
  return LABELS.has(label) ? i18n.t(`evaluation.label.${label as "pass" | "fail" | "needs_human"}`) : label;
}

const LABEL_STYLE: Record<string, string> = {
  pass: "text-emerald-300",
  fail: "text-rose-300",
  needs_human: "text-amber-300",
};

/**
 * 採点（#356。評価の移り方 4）：公開の先に今出ている本を、あとから採点する。
 * 機械の採点はすぐ終わり、利用枠を使わない。LLM の採点は本番と同じサブスクで、押したときだけ動く（数分かかる）。
 * 物差しごとに、いちばん新しい採点を章ごとに並べる。
 */
export function EvaluationPanel({ book }: { book: Book }) {
  const { t } = useTranslation();
  const [target, setTarget] = useState<PublishTarget>("production");
  const loaded = useEvaluations(book.id); // LLM の採点が動いているあいだは数秒おきに読み直す
  const evaluations = loaded.data;
  const reload = loaded.reload;
  const running = evaluations?.llm_running ?? false;
  const [busy, setBusy] = useState<string | null>(null);
  const [actionError, setError] = useState<string | null>(null);
  const error = actionError ?? loaded.error;

  const run = async (key: string, action: () => Promise<unknown>) => {
    setBusy(key);
    setError(null);
    try {
      await action();
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setBusy(null);
      reload();
    }
  };

  return (
    <div className="glass space-y-3 rounded-2xl p-5">
      <div className="flex items-center gap-3">
        <div className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-400/10 text-emerald-300">
          <ClipboardCheck size={20} />
        </div>
        <div className="flex-1">
          <div className="text-[15px] font-semibold text-slate-100">{t("evaluation.title")}</div>
          <div className="text-[12.5px] text-slate-400">{t("evaluation.about")}</div>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-1.5 text-[12.5px] text-slate-400">
          {t("evaluation.what")}
          <select
            aria-label={t("evaluation.target")}
            className="rounded-lg border border-white/10 bg-slate-950/60 px-2 py-1 text-[12.5px] text-slate-100"
            value={target}
            onChange={(event) => setTarget(event.target.value as PublishTarget)}
          >
            <option value="production">{t("evaluation.production")}</option>
            <option value="preview">{t("evaluation.preview")}</option>
          </select>
        </label>
        <button
          type="button"
          disabled={busy !== null}
          className={QUIET_BUTTON}
          onClick={() => void run("machine", () => api.evaluate(book.id, target))}
        >
          {busy === "machine" ? t("evaluation.scoring") : t("evaluation.machine")}
        </button>
        <button
          type="button"
          disabled={busy !== null || running || !evaluations?.llm_available}
          className={QUIET_BUTTON}
          onClick={() => void run("llm", () => api.evaluateWithLlm(book.id, target))}
        >
          {running ? t("evaluation.llmRunning") : t("evaluation.llm")}
        </button>
      </div>
      <p className="text-muted-foreground text-[11.5px]">{t("evaluation.hint")}</p>
      {evaluations && !evaluations.llm_available && (
        <p className="text-muted-foreground text-[12px]">{t("evaluation.llmUnavailable")}</p>
      )}
      {evaluations?.llm_error && (
        <p className="text-[12px] whitespace-pre-wrap text-rose-400">
          {t("evaluation.llmFailed", { error: evaluations.llm_error })}
        </p>
      )}
      {error && <p className="text-[12px] whitespace-pre-wrap text-rose-400">{error}</p>}
      {evaluations && evaluations.runs.length === 0 && (
        <p className="text-muted-foreground text-[12.5px]">{t("evaluation.none")}</p>
      )}
      {evaluations?.runs.map((item) => (
        <RunTable key={item.id} run={item} />
      ))}
    </div>
  );
}

/** 採点の 1 回を、章ごとの行・物差しの項目ごとの列で並べる。説明はマウスを乗せると出る。 */
function RunTable({ run }: { run: EvaluationRun }) {
  const { t } = useTranslation();
  const criteria = [...new Set(run.scores.map((score) => score.name))];
  const chapters = [...new Set(run.scores.map((score) => score.chapter_id))];
  const find = (chapter: string, name: string) =>
    run.scores.find((score) => score.chapter_id === chapter && score.name === name);
  return (
    <div className="rounded-xl border border-white/5 p-3 text-[12.5px]">
      <div className="mb-2 text-slate-300">
        <span className="mr-2 font-semibold">{run.rubric}</span>
        {t("evaluation.run", {
          target: t(`publish.target.${run.target}`),
          version: run.book_version.slice(0, 7),
          time: formatDateTime(run.finished_at),
        })}
      </div>
      {chapters.length === 0 ? (
        <p className="text-muted-foreground">{t("evaluation.noChapters")}</p>
      ) : (
        <table aria-label={t("evaluation.results", { rubric: run.rubric })} className="w-full text-left">
          <thead>
            <tr className="text-muted-foreground text-[11.5px]">
              <th className="py-1 pr-2 font-normal">{t("evaluation.chapter")}</th>
              {criteria.map((name) => (
                <th key={name} className="py-1 pr-2 font-normal">
                  {criterionLabel(name)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-white/5">
            {chapters.map((chapter) => (
              <tr key={chapter}>
                <td className="text-muted-foreground py-1 pr-2 font-mono">{chapter}</td>
                {criteria.map((name) => {
                  const score = find(chapter, name);
                  if (!score) return <td key={name} />;
                  return (
                    <td key={name} title={score.explanation} className={`py-1 pr-2 ${LABEL_STYLE[score.score_label]}`}>
                      {scoreLabel(score.score_label)}
                      {score.score_value !== null && t("evaluation.value", { value: score.score_value.toFixed(2) })}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
