import { useTranslation } from "react-i18next";
import { i18n } from "../../i18n";
import { FileText, Pencil } from "lucide-react";
import type { JsonSchema } from "./jsonSchema";
import { formatDateTime } from "../../lib/format";

type Requirements = Record<string, unknown>;

function isEmpty(value: unknown): boolean {
  return value === undefined || value === null || value === "" || (Array.isArray(value) && value.length === 0);
}

/** 選択肢の値は、画面の言語の言い方にする（#460） */
function optionLabel(field: JsonSchema, value: unknown): unknown {
  return typeof value === "string" ? (field.enumLabels?.[value] ?? value) : value;
}

function Value({ value }: { value: unknown }) {
  if (isEmpty(value)) return <p className="text-muted-foreground">{i18n.t("requirementsDocument.empty")}</p>;
  if (Array.isArray(value)) {
    return (
      <ul className="list-disc space-y-1 pl-5 marker:text-slate-500">
        {value.map((item, index) => (
          <li key={index}>{String(item)}</li>
        ))}
      </ul>
    );
  }
  if (typeof value === "object") {
    return <pre className="font-mono text-[12px] whitespace-pre-wrap">{JSON.stringify(value, null, 2)}</pre>;
  }
  return <p className="whitespace-pre-wrap">{String(value)}</p>;
}

/** 確定した要件書を 1 枚の文書として読む。「変える」でまた対話に戻る。 */
export function RequirementsDocument({
  title,
  schema,
  requirements,
  version,
  committedAt,
  pendingChanges,
  onEdit,
}: {
  title: string;
  schema: JsonSchema;
  requirements: Requirements;
  version: number;
  committedAt?: string;
  pendingChanges: boolean;
  onEdit: () => void;
}) {
  const { t } = useTranslation();
  const properties = Object.entries(schema.properties ?? {});
  const headline = String(requirements.title ?? "") || title;
  return (
    <article className="glass mx-auto max-w-3xl rounded-2xl px-8 py-7">
      <header className="mb-6 flex items-start gap-4 border-b border-white/10 pb-5">
        <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-violet-400/10 text-violet-300">
          <FileText size={20} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-muted-foreground text-[12px]">
            {t("requirementsDocument.version", { title, version })}
            {committedAt && t("requirementsDocument.committedAt", { time: formatDateTime(committedAt) })}
          </div>
          <h2 className="mt-0.5 text-[20px] leading-snug font-semibold text-slate-50">{headline}</h2>
        </div>
        <button
          type="button"
          onClick={onEdit}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-cyan-400/90 px-4 py-2 text-[13px] font-semibold text-slate-950 hover:bg-cyan-300"
        >
          <Pencil size={14} /> {t("requirementsDocument.edit")}
        </button>
      </header>
      {pendingChanges && (
        <div className="mb-5 rounded-lg bg-amber-400/10 px-3 py-2 text-[12px] text-amber-100 ring-1 ring-amber-400/25">
          {t("requirementsDocument.pending")}
        </div>
      )}
      <dl className="space-y-5">
        {properties
          .filter(([key]) => key !== "title")
          .map(([key, field]) => (
            <div key={key}>
              <dt className="mb-1 text-[13px] font-semibold text-cyan-200">{field.title ?? key}</dt>
              <dd className="text-[14px] leading-relaxed text-slate-200">
                <Value value={optionLabel(field, requirements[key])} />
              </dd>
            </div>
          ))}
      </dl>
    </article>
  );
}
