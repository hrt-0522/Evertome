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
      <ul className="marker:text-muted-foreground list-disc space-y-1 pl-5">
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
      <header className="border-border mb-6 flex items-start gap-4 border-b pb-5">
        <div className="bg-function/10 text-function grid h-10 w-10 shrink-0 place-items-center rounded-xl">
          <FileText size={20} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-muted-foreground text-[12px]">
            {t("requirementsDocument.version", { title, version })}
            {committedAt && t("requirementsDocument.committedAt", { time: formatDateTime(committedAt) })}
          </div>
          <h2 className="text-foreground mt-0.5 text-[20px] leading-snug font-semibold">{headline}</h2>
        </div>
        <button
          type="button"
          onClick={onEdit}
          className="bg-primary/90 text-primary-foreground hover:bg-primary inline-flex shrink-0 items-center gap-1.5 rounded-xl px-4 py-2 text-[13px] font-semibold"
        >
          <Pencil size={14} /> {t("requirementsDocument.edit")}
        </button>
      </header>
      {pendingChanges && (
        <div className="bg-warning/10 text-warning ring-warning/25 mb-5 rounded-lg px-3 py-2 text-[12px] ring-1">
          {t("requirementsDocument.pending")}
        </div>
      )}
      <dl className="space-y-5">
        {properties
          .filter(([key]) => key !== "title")
          .map(([key, field]) => (
            <div key={key}>
              <dt className="text-primary mb-1 text-[13px] font-semibold">{field.title ?? key}</dt>
              <dd className="text-foreground text-[14px] leading-relaxed">
                <Value value={optionLabel(field, requirements[key])} />
              </dd>
            </div>
          ))}
      </dl>
    </article>
  );
}
