import { useTranslation } from "react-i18next";
import { AlertTriangle, CheckCircle2, Plus, Save, X } from "lucide-react";
import { useState } from "react";
import type { JsonSchema } from "./jsonSchema";

type Draft = Record<string, unknown>;

/** 要件書の下書き。項目の形（JSON Schema）から入力欄を作り、直接直せる。 */
export function DraftPanel({
  schema,
  draft,
  problems,
  disabled,
  onSave,
}: {
  schema: JsonSchema;
  draft: Draft;
  problems: string[];
  disabled: boolean;
  onSave: (draft: Draft) => Promise<void>;
}) {
  // あなたが直しはじめるまでは、エージェントの下書きをそのまま出す。
  // 直しはじめたら、その写し（local）を出し、エージェントの更新では上書きしない
  const { t } = useTranslation();
  const [local, setLocal] = useState<Draft | null>(null);
  const [saving, setSaving] = useState(false);
  const edited = local !== null;
  const shown = local ?? draft;

  const properties = Object.entries(schema.properties ?? {});
  const required = new Set(schema.required ?? []);

  return (
    <div className="space-y-4">
      {properties.map(([key, field]) => (
        <div key={key}>
          <label
            htmlFor={`draft-field-${key}`}
            className="mb-1 flex items-center gap-1.5 text-[12px] font-medium text-slate-300"
          >
            {field.title ?? key}
            {required.has(key) && <span className="text-[10px] text-rose-300">{t("draft.required")}</span>}
          </label>
          {field.description && <div className="text-muted-foreground mb-1 text-[11px]">{field.description}</div>}
          <FieldEditor
            id={`draft-field-${key}`}
            field={field}
            value={shown[key]}
            disabled={disabled}
            onChange={(value) => {
              setLocal((previous) => ({ ...(previous ?? draft), [key]: value }));
            }}
          />
        </div>
      ))}
      {edited && (
        <button
          type="button"
          disabled={saving || disabled}
          onClick={async () => {
            setSaving(true);
            try {
              if (local) await onSave(local);
              setLocal(null);
            } finally {
              setSaving(false);
            }
          }}
          className="inline-flex items-center gap-1.5 rounded-lg bg-white/10 px-3 py-1.5 text-[12px] text-slate-100 hover:bg-white/15"
        >
          <Save size={13} /> {t("draft.save")}
        </button>
      )}
      {edited && (
        <button
          type="button"
          onClick={() => setLocal(null)}
          className="text-muted-foreground ml-2 text-[12px] hover:text-slate-300"
        >
          {t("draft.discard")}
        </button>
      )}
      <div
        className={`rounded-xl px-3 py-2.5 text-[12px] ring-1 ${problems.length ? "bg-amber-400/5 ring-amber-400/20" : "bg-lime-400/5 ring-lime-400/20"}`}
      >
        {problems.length ? (
          <>
            <div className="mb-1 flex items-center gap-1.5 font-medium text-amber-200">
              <AlertTriangle size={13} /> {t("draft.problems")}
            </div>
            <ul className="list-disc space-y-0.5 pl-5 text-amber-100/80">
              {problems.map((problem) => (
                <li key={problem}>{problem}</li>
              ))}
            </ul>
          </>
        ) : (
          <div className="flex items-center gap-1.5 text-lime-200">
            <CheckCircle2 size={13} /> {t("draft.passed")}
          </div>
        )}
      </div>
    </div>
  );
}

function FieldEditor({
  id,
  field,
  value,
  disabled,
  onChange,
}: {
  /** 項目の名札（label）とつなぐ。入力の名前として読み上げられる */
  id: string;
  field: JsonSchema;
  value: unknown;
  disabled: boolean;
  onChange: (value: unknown) => void;
}) {
  const { t } = useTranslation();
  const inputClass =
    "w-full rounded-lg bg-black/30 px-3 py-2 text-[13px] text-slate-100 ring-1 ring-white/10 placeholder:text-slate-600 focus:outline-none focus:ring-cyan-400/50";

  if (field.enum) {
    return (
      <select
        id={id}
        value={(value as string) ?? ""}
        disabled={disabled}
        onChange={(event) => onChange(event.target.value || undefined)}
        className={inputClass}
      >
        <option value="">{t("draft.undecided")}</option>
        {field.enum.map((option) => (
          <option key={option} value={option}>
            {field.enumLabels?.[option] ?? option}
          </option>
        ))}
      </select>
    );
  }
  if (field.type === "array") {
    return (
      <ListEditor
        id={id}
        values={Array.isArray(value) ? (value as string[]) : []}
        disabled={disabled}
        onChange={onChange}
      />
    );
  }
  const text = typeof value === "string" ? value : value == null ? "" : JSON.stringify(value);
  return (
    <textarea
      id={id}
      value={text}
      disabled={disabled}
      rows={text.length > 60 ? 3 : 1}
      onChange={(event) => onChange(event.target.value || undefined)}
      placeholder={t("draft.undecided")}
      className={`${inputClass} resize-y`}
    />
  );
}

function ListEditor({
  id,
  values,
  disabled,
  onChange,
}: {
  id: string;
  values: string[];
  disabled: boolean;
  onChange: (value: string[]) => void;
}) {
  const { t } = useTranslation();
  const [entry, setEntry] = useState("");
  return (
    <div className="space-y-1.5">
      {values.map((item, index) => (
        <div
          key={`${item}-${index}`}
          className="flex items-center gap-2 rounded-lg bg-black/30 px-3 py-1.5 text-[13px] text-slate-100 ring-1 ring-white/10"
        >
          <span className="flex-1">{item}</span>
          <button
            type="button"
            disabled={disabled}
            aria-label={t("draft.remove")}
            onClick={() => onChange(values.filter((_, i) => i !== index))}
            className="text-muted-foreground hover:text-rose-300"
          >
            <X size={13} />
          </button>
        </div>
      ))}
      <div className="flex gap-2">
        <input
          id={id}
          value={entry}
          disabled={disabled}
          onChange={(event) => setEntry(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && entry.trim()) {
              event.preventDefault();
              onChange([...values, entry.trim()]);
              setEntry("");
            }
          }}
          placeholder={t("draft.addPlaceholder")}
          className="flex-1 rounded-lg bg-black/30 px-3 py-1.5 text-[13px] text-slate-100 ring-1 ring-white/10 placeholder:text-slate-600 focus:ring-cyan-400/50 focus:outline-none"
        />
        <button
          type="button"
          disabled={disabled || !entry.trim()}
          onClick={() => {
            onChange([...values, entry.trim()]);
            setEntry("");
          }}
          className="rounded-lg bg-white/5 px-2 text-slate-300 ring-1 ring-white/10 hover:bg-white/10 disabled:text-slate-600"
          aria-label={t("draft.add")}
        >
          <Plus size={14} />
        </button>
      </div>
    </div>
  );
}
