import { useTranslation } from "react-i18next";
import { Check, Send } from "lucide-react";
import { useState } from "react";
import type { IntakeQuestion } from "../../api/models";

export type Answers = Record<string, string | string[]>;

/**
 * 質問への答えの状態。質問のカード（対話の流れの中に出す）と、送る欄（下に固定）で分けて使う。
 * 分けるのは、質問が多いときに送る欄の側が伸びて、対話が見えなくなるのを防ぐため。
 */
export function useQuestionAnswers(questions: IntakeQuestion[]) {
  const [answers, setAnswers] = useState<Answers>({});
  const [others, setOthers] = useState<Record<string, string>>({});
  const [text, setText] = useState("");

  // 新しい質問が来たら、前の答えを描画の途中で捨てる。
  // 読み直しで同じ質問が来たときは捨てない（質問の中身で比べる。配列そのものは読み直すたびに変わる）
  const questionsKey = questions.map((question) => `${question.id}:${question.text}`).join("|");
  const [shownKey, setShownKey] = useState(questionsKey);
  if (shownKey !== questionsKey) {
    setShownKey(questionsKey);
    setAnswers({});
    setOthers({});
    setText("");
  }

  const toggle = (question: IntakeQuestion, option: string) => {
    setAnswers((previous) => {
      if (question.kind === "multiple") {
        const current = (previous[question.id] as string[] | undefined) ?? [];
        const next = current.includes(option) ? current.filter((value) => value !== option) : [...current, option];
        return { ...previous, [question.id]: next };
      }
      return { ...previous, [question.id]: previous[question.id] === option ? "" : option };
    });
  };

  const collected = (): Answers => {
    const result: Answers = {};
    for (const question of questions) {
      const chosen = answers[question.id];
      const other = others[question.id]?.trim();
      if (question.kind === "multiple") {
        const values = [...((chosen as string[] | undefined) ?? []), ...(other ? [other] : [])];
        if (values.length) result[question.id] = values;
      } else {
        const value = other || (chosen as string | undefined) || "";
        if (value) result[question.id] = value;
      }
    }
    return result;
  };

  const ready = Object.keys(collected()).length > 0 || text.trim().length > 0;
  return { questions, answers, others, setOthers, text, setText, toggle, collected, ready };
}

export type QuestionAnswers = ReturnType<typeof useQuestionAnswers>;

/** エージェントの質問と、選択肢のボタン。選択肢にないことは書いて答えられる。 */
export function QuestionCards({ form, disabled }: { form: QuestionAnswers; disabled: boolean }) {
  const { t } = useTranslation();
  const { questions, answers, others, setOthers, toggle } = form;
  if (!questions.length) return null;
  return (
    <div className="space-y-3">
      {questions.map((question) => (
        <div key={question.id} className="bg-muted ring-border rounded-xl p-3 ring-1">
          <div className="text-foreground mb-2 text-[13px] font-medium">{question.text}</div>
          {question.kind !== "text" && question.options.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {question.options.map((option) => {
                const chosen =
                  question.kind === "multiple"
                    ? ((answers[question.id] as string[] | undefined) ?? []).includes(option)
                    : answers[question.id] === option;
                return (
                  <button
                    key={option}
                    type="button"
                    disabled={disabled}
                    aria-pressed={chosen}
                    onClick={() => toggle(question, option)}
                    className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-left text-[12.5px] ring-1 transition ${
                      chosen
                        ? "bg-primary/15 text-primary ring-primary/50"
                        : "bg-muted text-foreground ring-border hover:bg-accent"
                    }`}
                  >
                    {chosen && <Check size={12} />}
                    {option}
                  </button>
                );
              })}
            </div>
          )}
          {question.kind === "multiple" && (
            <div className="text-muted-foreground mt-1.5 text-[11px]">{t("question.multiple")}</div>
          )}
          {(question.kind === "text" || question.allow_other) && (
            <input
              value={others[question.id] ?? ""}
              disabled={disabled}
              onChange={(event) => setOthers((previous) => ({ ...previous, [question.id]: event.target.value }))}
              placeholder={question.kind === "text" ? t("question.textPlaceholder") : t("question.otherPlaceholder")}
              className="bg-inset text-foreground ring-border placeholder:text-muted-foreground focus:ring-primary/50 mt-2 w-full rounded-lg px-3 py-2 text-[13px] ring-1 focus:outline-none"
            />
          )}
        </div>
      ))}
    </div>
  );
}

/** 送る欄（対話の下に固定）。 */
export function Composer({
  form,
  disabled,
  onSubmit,
  submitLabel,
  placeholder,
}: {
  form: QuestionAnswers;
  disabled: boolean;
  onSubmit: (answers: Answers, text: string) => void;
  submitLabel?: string;
  placeholder?: string;
}) {
  const { t } = useTranslation();
  const { questions, text, setText, collected, ready } = form;
  const send = () => {
    if (ready && !disabled) onSubmit(collected(), text.trim());
  };
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        send();
      }}
      className="flex items-end gap-2"
    >
      <textarea
        value={text}
        disabled={disabled}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) send();
        }}
        rows={2}
        placeholder={
          placeholder ?? (questions.length ? t("question.extraPlaceholder") : t("question.answerPlaceholder"))
        }
        className="bg-inset text-foreground ring-border placeholder:text-muted-foreground focus:ring-primary/50 max-h-32 min-h-[44px] flex-1 resize-y rounded-xl px-3 py-2 text-[13px] ring-1 focus:outline-none"
      />
      <button
        type="submit"
        disabled={!ready || disabled}
        className="bg-primary/90 text-primary-foreground hover:bg-primary disabled:bg-secondary disabled:text-muted-foreground inline-flex h-[44px] items-center gap-1.5 rounded-xl px-4 text-[13px] font-semibold disabled:cursor-not-allowed"
      >
        <Send size={14} /> {submitLabel ?? t("question.answer")}
      </button>
    </form>
  );
}
