import { useTranslation } from "react-i18next";
import { useState } from "react";
import type { Schemas } from "../../api/models";
import { api } from "../../api/client";
import { Button } from "../ui/button";
import { Input } from "../ui/input";

type Selection = Schemas["Policy"] | null;
type Route = Schemas["Route"];

export function Sources({
  value,
  onChange,
  locked = false,
}: {
  value: Selection;
  onChange: (value: Selection) => void;
  locked?: boolean;
}) {
  const { t } = useTranslation();
  const routes = value?.routes ?? [];
  function edit(i: number, patch: Partial<Route>) {
    onChange({ routes: routes.map((row, j) => (i === j ? { ...row, ...patch } : row)) });
  }
  return (
    <fieldset className="space-y-2 text-sm">
      <legend className="mb-1 font-semibold">{t("sourceSelection.title")}</legend>
      <label>
        <input
          type="checkbox"
          checked={value !== null}
          disabled={locked}
          onChange={(e) => onChange(e.target.checked ? { routes: [] } : null)}
        />{" "}
        {t("sourceSelection.limit")}
      </label>
      <p className="text-muted-foreground text-xs">
        {value === null
          ? t("sourceSelection.legacy")
          : routes.length
            ? routes.map((r) => r.kind.toUpperCase() + " " + r.target).join(" ／ ")
            : t("sourceSelection.empty")}
      </p>
      {value && (
        <>
          {routes.map((r, i) => (
            <div key={i} className="space-y-2 rounded border p-2">
              <div className="flex items-center gap-2">
                <strong>{r.kind.toUpperCase()}</strong>
                <Input
                  aria-label={
                    r.kind === "web"
                      ? t("sourceSelection.url")
                      : r.kind === "rag"
                        ? t("sourceSelection.collection")
                        : t("sourceSelection.server")
                  }
                  placeholder={
                    r.kind === "web"
                      ? "docs.example.com"
                      : r.kind === "rag"
                        ? t("sourceSelection.sampleRag")
                        : t("sourceSelection.sampleMcp")
                  }
                  value={r.target}
                  onChange={(e) => edit(i, { target: e.target.value })}
                />
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => onChange({ routes: routes.filter((_, j) => j !== i) })}
                >
                  {t("sourceSelection.remove")}
                </Button>
              </div>
              {r.kind === "web" && (
                <>
                  <select
                    aria-label={t("sourceSelection.scope")}
                    value={r.mode}
                    onChange={(e) => edit(i, { mode: e.target.value as Route["mode"] })}
                  >
                    <option value="host">{t("sourceSelection.host")}</option>
                    <option value="subdomains">{t("sourceSelection.children")}</option>
                    <option value="exact">{t("sourceSelection.exact")}</option>
                    <option value="tree">{t("sourceSelection.tree")}</option>
                  </select>
                  <p>{t("sourceSelection.example")}</p>
                </>
              )}
              {r.kind === "mcp" && (
                <>
                  <Input
                    aria-label={t("sourceSelection.uri")}
                    placeholder="manual://hr/policy"
                    value={r.uri ?? ""}
                    onChange={(e) => edit(i, { uri: e.target.value })}
                  />
                  <select
                    aria-label={t("sourceSelection.operation")}
                    value={r.tool ?? ""}
                    onChange={(e) => edit(i, { tool: e.target.value })}
                  >
                    <option value="">{t("sourceSelection.only")}</option>
                    <option>search</option>
                    <option>search_documents</option>
                  </select>
                </>
              )}
            </div>
          ))}
          <div className="flex flex-wrap gap-1">
            {(["web", "rag", "mcp"] as const).map((kind) => (
              <Button
                type="button"
                variant="outline"
                key={kind}
                onClick={() =>
                  onChange({ routes: [...routes, { kind, target: "", mode: kind === "web" ? "host" : "exact" }] })
                }
              >
                {t("sourceSelection.add", { kind: kind.toUpperCase() })}
              </Button>
            ))}
          </div>
          <p className="text-xs">{t("sourceSelection.note")}</p>
        </>
      )}
      <p className="text-muted-foreground text-xs">{t("sourceSelection.separate")}</p>
    </fieldset>
  );
}

export function SourceSettings({
  bookId,
  settings,
  reload,
}: {
  bookId: string;
  settings: Schemas["BookSettings"];
  reload: () => void;
}) {
  const { t } = useTranslation();
  const [value, set] = useState<Selection>(settings.sources ?? null);
  const [status, message] = useState("");
  async function save() {
    try {
      await api.updateSettings(bookId, { sources: value }, settings.etag);
      message(t("sourceSelection.saved"));
      reload();
    } catch (error) {
      message(String(error));
    }
  }
  return (
    <div className="space-y-3 rounded border p-4">
      <Sources
        value={value}
        locked={!!settings.sources}
        onChange={(v) => {
          set(v);
          message("");
        }}
      />
      {value && (
        <Button type="button" onClick={() => void save()}>
          {t("sourceSelection.save")}
        </Button>
      )}
      <p role="status">{status}</p>
    </div>
  );
}
