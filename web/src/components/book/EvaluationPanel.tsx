import { ClipboardCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";
import type { Book, EvaluationRun, Evaluations, PublishTarget } from "../../api/types";
import { formatDateTime } from "../../lib/format";

const errorText = (caught: unknown) => (caught instanceof Error ? caught.message : String(caught));

const QUIET_BUTTON =
  "rounded-lg border border-white/10 px-3 py-1.5 text-[12.5px] text-slate-300 hover:bg-white/5 disabled:opacity-50";

const TARGET_LABELS: Record<PublishTarget, string> = { production: "公開", preview: "テスト公開" };

const CRITERION_LABELS: Record<string, string> = {
  citation_density: "出典の密度",
  section_structure: "節の見出し",
  sentence_length: "一文の長さ",
  accuracy: "内容の正しさ",
  clarity: "分かりやすさ",
  flow: "説明の流れ",
};

const LABEL_TEXT: Record<string, string> = { pass: "合格", fail: "不合格", needs_human: "人の確認" };
const LABEL_STYLE: Record<string, string> = {
  pass: "text-emerald-300",
  fail: "text-rose-300",
  needs_human: "text-amber-300",
};

// LLM の採点が動いているあいだ、結果を読み直す間隔
const POLL_MILLISECONDS = 3000;

/**
 * 採点（#356。評価の移り方 4）：公開の先に今出ている本を、あとから採点する。
 * 機械の採点はすぐ終わり、利用枠を使わない。LLM の採点は本番と同じサブスクで、押したときだけ動く（数分かかる）。
 * 物差しごとに、いちばん新しい採点を章ごとに並べる。
 */
export function EvaluationPanel({ book }: { book: Book }) {
  const [target, setTarget] = useState<PublishTarget>("production");
  const [evaluations, setEvaluations] = useState<Evaluations | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(() => {
    api
      .evaluations(book.id)
      .then(setEvaluations)
      .catch((caught) => setError(errorText(caught)));
  }, [book.id]);
  useEffect(reload, [reload]);

  const running = evaluations?.llm_running ?? false;
  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(reload, POLL_MILLISECONDS);
    return () => window.clearInterval(timer);
  }, [running, reload]);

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
          <div className="text-[15px] font-semibold text-slate-100">採点する</div>
          <div className="text-[12.5px] text-slate-400">
            出ている本を、関門とは別の物差しであとから採点します。本は変えません。
          </div>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-1.5 text-[12.5px] text-slate-400">
          採点するもの
          <select
            aria-label="採点する公開の先"
            className="rounded-lg border border-white/10 bg-slate-950/60 px-2 py-1 text-[12.5px] text-slate-100"
            value={target}
            onChange={(event) => setTarget(event.target.value as PublishTarget)}
          >
            <option value="production">公開に出ている本</option>
            <option value="preview">テスト公開に出ている本</option>
          </select>
        </label>
        <button
          type="button"
          disabled={busy !== null}
          className={QUIET_BUTTON}
          onClick={() => void run("machine", () => api.evaluate(book.id, target))}
        >
          {busy === "machine" ? "採点しています…" : "機械で採点する"}
        </button>
        <button
          type="button"
          disabled={busy !== null || running || !evaluations?.llm_available}
          className={QUIET_BUTTON}
          onClick={() => void run("llm", () => api.evaluateWithLlm(book.id, target))}
        >
          {running ? "LLM が採点しています…" : "LLM で採点する"}
        </button>
      </div>
      <p className="text-[11.5px] text-slate-500">
        機械の採点はすぐ終わり、利用枠を使いません。LLM の採点は本番と同じ利用枠を使い、章ごとに 1
        回ずつ聞くので数分かかります。
      </p>
      {evaluations && !evaluations.llm_available && (
        <p className="text-[12px] text-slate-500">このサーバーでは LLM の採点役を動かせません。</p>
      )}
      {evaluations?.llm_error && (
        <p className="text-[12px] whitespace-pre-wrap text-rose-400">
          前の LLM の採点が失敗しました：{evaluations.llm_error}
        </p>
      )}
      {error && <p className="text-[12px] whitespace-pre-wrap text-rose-400">{error}</p>}
      {evaluations && evaluations.runs.length === 0 && (
        <p className="text-[12.5px] text-slate-500">まだ採点していません。</p>
      )}
      {evaluations?.runs.map((item) => (
        <RunTable key={item.id} run={item} />
      ))}
    </div>
  );
}

/** 採点の 1 回を、章ごとの行・物差しの項目ごとの列で並べる。説明はマウスを乗せると出る。 */
function RunTable({ run }: { run: EvaluationRun }) {
  const criteria = [...new Set(run.scores.map((score) => score.name))];
  const chapters = [...new Set(run.scores.map((score) => score.chapter_id))];
  const find = (chapter: string, name: string) =>
    run.scores.find((score) => score.chapter_id === chapter && score.name === name);
  return (
    <div className="rounded-xl border border-white/5 p-3 text-[12.5px]">
      <div className="mb-2 text-slate-300">
        <span className="mr-2 font-semibold">{run.rubric}</span>
        {TARGET_LABELS[run.target]}に出ていた本のバージョン {run.book_version.slice(0, 7)}（
        {formatDateTime(run.finished_at)} に採点）
      </div>
      {chapters.length === 0 ? (
        <p className="text-slate-500">採点できる章がありませんでした。</p>
      ) : (
        <table aria-label={`${run.rubric}の結果`} className="w-full text-left">
          <thead>
            <tr className="text-[11.5px] text-slate-500">
              <th className="py-1 pr-2 font-normal">章</th>
              {criteria.map((name) => (
                <th key={name} className="py-1 pr-2 font-normal">
                  {CRITERION_LABELS[name] ?? name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-white/5">
            {chapters.map((chapter) => (
              <tr key={chapter}>
                <td className="py-1 pr-2 font-mono text-slate-500">{chapter}</td>
                {criteria.map((name) => {
                  const score = find(chapter, name);
                  if (!score) return <td key={name} />;
                  return (
                    <td key={name} title={score.explanation} className={`py-1 pr-2 ${LABEL_STYLE[score.score_label]}`}>
                      {LABEL_TEXT[score.score_label]}
                      {score.score_value !== null && `（${score.score_value.toFixed(2)}）`}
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
