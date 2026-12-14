import { Languages, Server } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useServer } from "../api/hooks";
import { PublishSettingsPanel } from "../components/book/PublishPanel";
import { LoginPanel } from "../components/layout/LoginPanel";
import { formatDateTime } from "../lib/format";
import { LANGUAGES, LANGUAGE_NAMES, setLanguage, type Language } from "../i18n";
import { SHELL_LABELS } from "../lib/router";

/**
 * 全体の設定（#360、docs/design/ui.md 2 節）：全部の本で共通のもの。
 * エージェントのログイン・公開の設定・サーバーの状態。
 */
export function SettingsPage() {
  const { t } = useTranslation();
  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <div>
        <h1 className="text-foreground text-xl font-semibold">{SHELL_LABELS.settings}</h1>
        <p className="text-muted-foreground text-[13px]">{t("settings.about")}</p>
      </div>
      <LanguageSettings />
      <LoginPanel />
      <PublishSettingsPanel />
      <ServerStatus />
    </div>
  );
}

/** 表示する言語（#429、ADR 0074）。選ぶとすぐ切り替わり、このブラウザに覚える。 */
function LanguageSettings() {
  const { t, i18n } = useTranslation();
  const current = i18n.language as Language;
  return (
    <section className="glass space-y-3 rounded-2xl p-4">
      <fieldset className="space-y-2">
        <legend className="flex items-center gap-3">
          <span className="bg-primary/10 text-primary grid h-9 w-9 shrink-0 place-items-center rounded-xl">
            <Languages size={17} />
          </span>
          <span className="text-foreground text-[14px] font-semibold">{t("settings.language.section")}</span>
        </legend>
        <p className="text-muted-foreground text-[12px]">
          {t("settings.language.about")} {t("settings.language.untranslated")}
        </p>
        <div className="text-foreground flex gap-4 text-[13px]">
          {LANGUAGES.map((language) => (
            <label key={language} lang={language} className="flex items-center gap-2">
              <input
                type="radio"
                name="language"
                value={language}
                checked={current === language}
                onChange={() => void setLanguage(language)}
              />
              {LANGUAGE_NAMES[language]}
            </label>
          ))}
        </div>
      </fieldset>
    </section>
  );
}

/** サーバーの状態：API のバージョン・本を置くフォルダ・起こした時刻・古いコードのままか。 */
function ServerStatus() {
  const { t } = useTranslation();
  const { data: server, error } = useServer();
  return (
    <section aria-label={t("settings.server.section")} className="glass space-y-3 rounded-2xl p-4">
      <div className="flex items-center gap-3">
        <div className="bg-function/10 text-function grid h-9 w-9 shrink-0 place-items-center rounded-xl">
          <Server size={17} />
        </div>
        <div className="text-foreground text-[14px] font-semibold">{t("settings.server.section")}</div>
      </div>
      {error && <p className="text-destructive text-[12px]">{error}</p>}
      {server && (
        <dl className="grid grid-cols-[10rem_1fr] gap-x-3 gap-y-1 text-[12.5px]">
          <dt className="text-muted-foreground">{t("settings.server.apiVersion")}</dt>
          <dd className="text-foreground font-mono">{server.api_version}</dd>
          <dt className="text-muted-foreground">{t("settings.server.booksDir")}</dt>
          <dd className="text-foreground font-mono break-all">{server.books_dir}</dd>
          <dt className="text-muted-foreground">{t("settings.server.startedAt")}</dt>
          <dd className="text-foreground">{formatDateTime(new Date(server.started_at * 1000).toISOString())}</dd>
          <dt className="text-muted-foreground">{t("settings.server.code")}</dt>
          <dd className={server.code_outdated ? "text-warning" : "text-foreground"}>
            {server.code_outdated ? t("settings.server.outdated") : t("settings.server.latest")}
          </dd>
        </dl>
      )}
    </section>
  );
}
