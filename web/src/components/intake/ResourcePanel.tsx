import { useTranslation } from "react-i18next";
import { File, FileImage, FileText, Loader2, Paperclip, TriangleAlert, X } from "lucide-react";
import { useRef, useState } from "react";
import { api } from "../../api/client";
import type { IntakeResource, IntakeState } from "../../api/models";

/**
 * 要件定義の資料（#71）：試験ガイドの PDF など、エージェントに読ませたいファイルを置く。
 * ドラッグ＆ドロップか「ファイルを選ぶ」で置く。種類は限定しない。
 * 置くと、エージェントが読めるか（PDF は文字に起こせたか）が出る。読めなくても置ける。
 */
export function ResourcePanel({
  bookId,
  resources,
  onChange,
}: {
  bookId: string;
  resources: IntakeResource[];
  onChange: (state: IntakeState) => void;
}) {
  const { t } = useTranslation();
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [placing, setPlacing] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const place = async (files: File[]) => {
    setError(null);
    for (const file of files) {
      setPlacing(file.name);
      try {
        onChange(await api.placeResource(bookId, file));
      } catch (caught) {
        setError(
          t("resources.error", {
            name: file.name,
            message: caught instanceof Error ? caught.message : String(caught),
          }),
        );
        break;
      }
    }
    setPlacing(null);
  };

  const remove = async (name: string) => {
    if (!window.confirm(t("resources.confirmRemove", { name }))) return;
    setError(null);
    try {
      onChange(await api.removeResource(bookId, name));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    }
  };

  return (
    <div
      role="region"
      aria-label={t("resources.title")}
      onDragOver={(event) => {
        if (!event.dataTransfer.types.includes("Files")) return;
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(event) => {
        event.preventDefault();
        setOver(false);
        void place(Array.from(event.dataTransfer.files));
      }}
      className={`mb-2 rounded-xl border border-dashed px-3 py-2 transition-colors ${
        over ? "border-cyan-300/70 bg-cyan-400/10" : "border-white/15 bg-white/[0.02]"
      }`}
    >
      <div className="flex flex-wrap items-center gap-2 text-[12px] text-slate-400">
        <Paperclip size={13} className="text-muted-foreground" />
        <span className="font-semibold text-slate-300">{t("resources.title")}</span>
        <span>{over ? t("resources.dropHere") : t("resources.drop")}</span>
        <button
          type="button"
          onClick={() => input.current?.click()}
          disabled={placing !== null}
          className="rounded-lg bg-white/5 px-2 py-0.5 text-slate-200 ring-1 ring-white/10 hover:bg-white/10 disabled:opacity-40"
        >
          {t("resources.choose")}
        </button>
        <span className="text-muted-foreground">{t("resources.hint")}</span>
        <input
          ref={input}
          type="file"
          multiple
          hidden
          onChange={(event) => {
            const files = Array.from(event.target.files ?? []);
            event.target.value = "";
            void place(files);
          }}
        />
      </div>
      {(resources.length > 0 || placing) && (
        <ul className="mt-2 max-h-36 space-y-1 overflow-y-auto">
          {resources.map((resource) => (
            <ResourceRow key={resource.name} resource={resource} onRemove={() => void remove(resource.name)} />
          ))}
          {placing && (
            <li className="flex items-center gap-2 text-[12px] text-cyan-200">
              <Loader2 size={13} className="animate-spin" /> {t("resources.placing", { name: placing })}
            </li>
          )}
        </ul>
      )}
      {error && <div className="mt-1.5 text-[12px] text-rose-300">{error}</div>}
    </div>
  );
}

function ResourceRow({ resource, onRemove }: { resource: IntakeResource; onRemove: () => void }) {
  const { t } = useTranslation();
  const Icon = resource.kind === "image" ? FileImage : resource.kind === "other" ? File : FileText;
  return (
    <li className="flex items-start gap-2 text-[12px]">
      <Icon size={13} className="text-muted-foreground mt-0.5 shrink-0" />
      <div className="min-w-0 flex-1">
        <span className="break-all text-slate-200">{resource.name}</span>
        <span className="text-muted-foreground ml-2">{formatSize(resource.size)}</span>
        <div className={resource.readable ? "text-lime-300/80" : "text-amber-300"}>
          {!resource.readable && <TriangleAlert size={12} className="mr-1 inline -translate-y-px" />}
          {resource.summary}
        </div>
      </div>
      <button
        type="button"
        onClick={onRemove}
        title={t("resources.remove")}
        aria-label={t("resources.removeNamed", { name: resource.name })}
        className="text-muted-foreground rounded p-0.5 hover:bg-white/5 hover:text-rose-300"
      >
        <X size={13} />
      </button>
    </li>
  );
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
