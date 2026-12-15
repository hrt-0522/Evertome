import { useTranslation } from "react-i18next";
import { i18n } from "../../i18n";
import { Globe } from "lucide-react";
import { type ReactNode, useId, useState } from "react";
import { api } from "../../api/client";
import {
  useAwaitJob,
  useDeployments,
  useInvalidate,
  usePublishConditions,
  usePublishSettings,
  useStore,
} from "../../api/hooks";
import { queryKeys } from "../../api/queries";
import type { Book, Deployment, JobInfo, PreviewConditions, PublishSettings, PublishTarget } from "../../api/models";
import { Link } from "@tanstack/react-router";
import { formatDateTime } from "../../lib/format";
import { settingsLink } from "../../lib/router";

/** サーバーが「何もしなかった」ときに返す文の一部（#440 で ID にする） */
const NOTHING_DONE = "何もしませんでした"; // i18n-ignore

const errorText = (caught: unknown) => (caught instanceof Error ? caught.message : String(caught));

/** 仕事の結果の一言を、中の URL（本の URL）だけリンクにして出す（#269） */
export function SummaryText({ text }: { text: string }) {
  const parts = text.split(/(https?:\/\/[^\s）。]+)/);
  return (
    <p>
      {parts.map((part, index) =>
        index % 2 === 1 ? (
          <a key={index} href={part} target="_blank" rel="noreferrer" className="text-primary font-mono underline">
            {part}
          </a>
        ) : (
          part
        ),
      )}
    </p>
  );
}

const INPUT =
  "min-w-0 flex-1 rounded-lg border border-border bg-popover px-2.5 py-1.5 font-mono text-[12.5px] text-foreground disabled:opacity-50";
const QUIET_BUTTON =
  "rounded-lg border border-border px-3 py-1.5 text-[12.5px] text-foreground hover:bg-muted disabled:opacity-50";

/**
 * 公開（#74）：本のサイトを公開用の GitHub リポジトリに push し、Cloudflare Pages が出す。
 * テスト公開は preview ブランチ（確認用の URL）、公開は main ブランチ（本番の URL）。押したときだけ出す。
 * 公開は、テスト公開に出ているものを作り直さずに上げる。前に出したものに戻せる（#319）。
 * 全部の本で共通の「公開の設定」は、全体の設定（/settings）で変える（#360）。ここでは今の値を見せるだけ。
 * 公開の先の設定と、テスト公開・公開（本番）の 2 枚のカードに分ける（#547）。
 */
export function PublishPanel({ book, onChange }: { book: Book; onChange: () => void }) {
  const { t } = useTranslation();
  const { data: settings, error: settingsError } = usePublishSettings();

  const configured = !!settings?.repo_url;
  return (
    <div className="space-y-4">
      <section aria-label={t("publish.setup")} className="glass space-y-3 rounded-2xl p-5">
        <div className="flex items-center gap-3">
          <div className="bg-primary/10 text-primary grid h-10 w-10 place-items-center rounded-xl">
            <Globe size={20} />
          </div>
          <div className="flex-1">
            <h2 className="text-foreground text-[15px] font-semibold">{t("publish.setup")}</h2>
            <div className="text-muted-foreground text-[12.5px]">{t("publish.setupAbout")}</div>
          </div>
        </div>
        {settingsError && <p className="text-destructive text-[12px]">{settingsError}</p>}
        {settings && <SettingsSummary settings={settings} />}
        {/* 保存した名前が変わったら、欄を新しい名前で作り直す */}
        <SlugForm key={book.publish_slug} book={book} onChange={onChange} />
      </section>
      <PublishTargets
        book={book}
        siteUrlSet={!!settings?.site_url}
        blocker={!configured ? t("publish.needRepo") : !book.publish_slug ? t("publish.needSlug") : null}
      />
    </div>
  );
}

/** 公開の設定の今の値と、変える場所（全体の設定）へのリンク。 */
function SettingsSummary({ settings }: { settings: PublishSettings }) {
  const { t } = useTranslation();
  return (
    <div className="text-muted-foreground flex items-center gap-3 text-[12.5px]">
      <div className="min-w-0 flex-1 space-y-0.5">
        <div className="truncate">
          {t("publish.repo")}
          <span className="text-foreground font-mono">{settings.repo_url || t("publish.notSet")}</span>
        </div>
        <div className="truncate">
          {t("publish.site")}
          <span className="text-foreground font-mono">{settings.site_url || t("publish.notSet")}</span>
        </div>
      </div>
      <Link {...settingsLink()} className={QUIET_BUTTON}>
        {t("publish.change")}
      </Link>
    </div>
  );
}

/** 全体の設定のページに置く「公開の設定」（全部の本で共通。#360）。 */
export function PublishSettingsPanel() {
  const { t } = useTranslation();
  const { data: settings, error } = usePublishSettings();
  const store = useStore();
  const setSettings = (value: PublishSettings) => store(queryKeys.publishSettings(), value);
  return (
    <section aria-label={t("publish.settings")} className="glass space-y-3 rounded-2xl p-4">
      <div className="flex items-center gap-3">
        <div className="bg-primary/10 text-primary grid h-9 w-9 shrink-0 place-items-center rounded-xl">
          <Globe size={17} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-foreground text-[14px] font-semibold">{t("publish.settings")}</div>
          <div className="text-muted-foreground text-[12px]">{t("publish.settingsAbout")}</div>
        </div>
      </div>
      {error && <p className="text-destructive text-[12px]">{error}</p>}
      {settings && <SettingsForm settings={settings} onSaved={setSettings} />}
    </section>
  );
}

/** 公開の設定の欄。入れてあれば畳んでおく。 */
function SettingsForm({ settings, onSaved }: { settings: PublishSettings; onSaved: (value: PublishSettings) => void }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(!settings.repo_url);
  const [draft, setDraft] = useState({ repo_url: settings.repo_url, site_url: settings.site_url });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      // ほかの画面で先に変えられていたら、412 で断られる（読み直してから入れ直す）
      const saved = await api.savePublishSettings(draft, settings.etag);
      onSaved(saved);
      setDraft({ repo_url: saved.repo_url, site_url: saved.site_url });
      setOpen(!saved.repo_url);
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setBusy(false);
    }
  };

  if (!open) {
    return (
      <div className="text-muted-foreground flex items-center gap-3 text-[12.5px]">
        <div className="min-w-0 flex-1 space-y-0.5">
          <div className="truncate">
            {t("publish.repo")}
            <span className="text-foreground font-mono">{settings.repo_url}</span>
          </div>
          <div className="truncate">
            {t("publish.site")}
            <span className="text-foreground font-mono">{settings.site_url || t("publish.notSet")}</span>
          </div>
        </div>
        <button type="button" className={QUIET_BUTTON} onClick={() => setOpen(true)}>
          {t("publish.change")}
        </button>
      </div>
    );
  }
  return (
    <form
      className="border-border space-y-2 rounded-xl border p-3"
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <label className="text-muted-foreground flex items-center gap-2 text-[12.5px]">
        <span className="w-40 shrink-0">{t("publish.repoUrl")}</span>
        <input
          aria-label={t("publish.repoUrl")}
          className={INPUT}
          value={draft.repo_url}
          disabled={busy}
          placeholder={t("publish.repoPlaceholder")}
          onChange={(event) => setDraft({ ...draft, repo_url: event.target.value })}
        />
      </label>
      <label className="text-muted-foreground flex items-center gap-2 text-[12.5px]">
        <span className="w-40 shrink-0">{t("publish.siteUrlOptional")}</span>
        <input
          aria-label={t("publish.siteUrl")}
          className={INPUT}
          value={draft.site_url}
          disabled={busy}
          placeholder={t("publish.sitePlaceholder")}
          onChange={(event) => setDraft({ ...draft, site_url: event.target.value })}
        />
      </label>
      <p className="text-muted-foreground text-[11.5px]">{t("publish.siteHint")}</p>
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={busy || !draft.repo_url.trim()}
          className="bg-primary text-foreground rounded-lg px-3 py-1.5 text-[12.5px] disabled:opacity-50"
        >
          {t("publish.save")}
        </button>
        {settings.repo_url && (
          <button
            type="button"
            disabled={busy}
            className={QUIET_BUTTON}
            onClick={() => {
              setDraft({ repo_url: settings.repo_url, site_url: settings.site_url });
              setOpen(false);
              setError(null);
            }}
          >
            {t("publish.cancel")}
          </button>
        )}
      </div>
      {error && <p className="text-destructive text-[12px]">{error}</p>}
    </form>
  );
}

/** 本ごとの公開用の名前（URL のフォルダ名）。 */
function SlugForm({ book, onChange }: { book: Book; onChange: () => void }) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState(book.publish_slug);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const invalidate = useInvalidate();

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.updateSettings(book.id, { publish_slug: draft });
      onChange();
      invalidate(queryKeys.delivery(book.id)); // 公開の条件は名前で変わる
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <label className="text-muted-foreground flex items-center gap-2 text-[12.5px]">
        <span className="w-40 shrink-0">{t("publish.slug")}</span>
        <input
          aria-label={t("publish.slugLabel")}
          className={INPUT}
          value={draft}
          disabled={busy}
          placeholder="devops"
          onChange={(event) => setDraft(event.target.value)}
        />
        <button
          type="submit"
          disabled={busy || draft.trim() === book.publish_slug || !draft.trim()}
          className={QUIET_BUTTON}
        >
          {t("publish.saveSlug")}
        </button>
      </label>
      <p className="text-muted-foreground mt-1 text-[11.5px]">{t("publish.slugHint")}</p>
      {error && <p className="text-destructive mt-1 text-[12px]">{error}</p>}
    </form>
  );
}

/** 出した 1 回を 1 行で：本のバージョン・いつ・どうやって。 */
function deploymentLine(deployment: Deployment) {
  return i18n.t("publish.deployment", {
    version: deployment.book_version.slice(0, 7),
    time: formatDateTime(deployment.finished_at),
    action: i18n.t(`publish.action.${deployment.action}`),
  });
}

/**
 * テスト公開と公開（本番）のカード（#319・#547）。カードごとに、今出ているもの・ボタン・前に出したものに戻す。
 * テスト公開は本のバージョンからリリースを作って出し、公開はテスト公開に出ているリリースを作り直さずに上げる。
 * 公開の条件は、上げる前に見るものなので、公開のカードに置く。最後の結果は 2 枚の下に出す。
 */
function PublishTargets({ book, siteUrlSet, blocker }: { book: Book; siteUrlSet: boolean; blocker: string | null }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState<string | null>(null);
  const [summary, setSummary] = useState<string | null>(null);
  const [actionError, setError] = useState<string | null>(null);
  // 公開の先の様子と条件。公開・バージョンの記録が変わった知らせで読み直す（queries.ts）
  const deploymentsQuery = useDeployments(book.id);
  const conditionsQuery = usePublishConditions(book.id);
  const deployments = deploymentsQuery.data;
  const conditions = conditionsQuery.data;
  const error = actionError ?? deploymentsQuery.error ?? conditionsQuery.error;
  const invalidate = useInvalidate();
  const reload = () => invalidate(queryKeys.delivery(book.id));
  const awaitJob = useAwaitJob();

  // 公開・戻すは仕事（202）。受け付けたら、終わるまで仕事の知らせで待つ（#269）
  const run = async (key: string, action: () => Promise<JobInfo>) => {
    setBusy(key);
    setError(null);
    setSummary(null);
    try {
      const job = await awaitJob(await action());
      setSummary(job.summary ?? "");
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setBusy(null);
      reload();
    }
  };

  const environment = (target: PublishTarget) => deployments?.environments.find((item) => item.target === target);
  const previewNow = environment("preview")?.current ?? null;
  const card = (target: "preview" | "production") => {
    const item = environment(target);
    const disabled = busy !== null || blocker !== null || (target === "production" && previewNow === null);
    return (
      <TargetCard
        key={target}
        target={target}
        current={item?.current ?? null}
        rollbackCandidates={!blocker ? (item?.rollback_candidates ?? []) : []}
        busy={busy}
        button={
          <button
            type="button"
            disabled={disabled}
            className={
              target === "preview"
                ? "border-primary/40 text-primary hover:bg-primary/10 rounded-lg border px-3.5 py-1.5 text-[13px] font-semibold disabled:opacity-50"
                : "bg-primary/90 text-primary-foreground hover:bg-primary rounded-lg px-3.5 py-1.5 text-[13px] font-semibold disabled:opacity-50"
            }
            onClick={() => void run(target, () => api.publish(book.id, target))}
          >
            {busy === target
              ? t(target === "preview" ? "publish.previewing" : "publish.publishing")
              : t(`publish.target.${target}`)}
          </button>
        }
        onRollback={(candidate) =>
          void run(`rollback-${target}-${candidate.release_id}`, () =>
            api.rollback(book.id, target, candidate.release_id),
          )
        }
      >
        {target === "production" && !blocker && (
          <>
            <p className="text-muted-foreground text-[11.5px]">
              {previewNow
                ? t("publish.promoteHint", { deployment: deploymentLine(previewNow) })
                : t("publish.promoteFirst")}
            </p>
            {conditions?.preview && <ConditionsList conditions={conditions.preview} />}
          </>
        )}
      </TargetCard>
    );
  };

  return (
    <div className="space-y-3">
      {blocker && <p className="text-muted-foreground text-[12px]">{blocker}</p>}
      <div className="grid gap-4 md:grid-cols-2">{(["preview", "production"] as const).map(card)}</div>
      {busy && <p className="text-muted-foreground text-[12px]">{t("publish.wait")}</p>}
      {error && <p className="text-destructive text-[12px] whitespace-pre-wrap">{error}</p>}
      {summary !== null && (
        <div className="glass text-foreground rounded-2xl p-4 text-[12.5px]">
          <SummaryText text={summary} />
          {!summary.includes("http") && !summary.includes(NOTHING_DONE) && (
            <p className="text-muted-foreground mt-1">
              {siteUrlSet ? t("publish.previewUrlHint") : t("publish.siteUrlHint")}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

/** 公開の先 1 つのカード：何のための先か・今出ているもの・ボタン・前に出したものに戻す。 */
function TargetCard({
  target,
  current,
  rollbackCandidates,
  busy,
  button,
  onRollback,
  children,
}: {
  target: "preview" | "production";
  current: Deployment | null;
  rollbackCandidates: Deployment[];
  busy: string | null;
  button: ReactNode;
  onRollback: (candidate: Deployment) => void;
  children?: ReactNode;
}) {
  const { t } = useTranslation();
  const titleId = useId();
  return (
    <section aria-labelledby={titleId} className="glass flex flex-col gap-3 rounded-2xl p-5">
      <div>
        <h2 id={titleId} className="text-foreground text-[15px] font-semibold">
          {t(`publish.target.${target}`)}
        </h2>
        <p className="text-muted-foreground text-[12.5px]">{t(`publish.targetAbout.${target}`)}</p>
      </div>
      <div className="border-border rounded-xl border p-3 text-[12.5px]">
        <div className="text-muted-foreground text-[11.5px]">{t("publish.current")}</div>
        <div className="text-foreground">
          {current ? (
            deploymentLine(current)
          ) : (
            <span className="text-muted-foreground">{t("publish.notDeployed")}</span>
          )}
        </div>
      </div>
      <div>{button}</div>
      {children}
      {rollbackCandidates.length > 0 && (
        <div className="text-muted-foreground flex flex-wrap items-center gap-1.5 text-[11.5px]">
          {t("publish.rollbackTo")}
          {rollbackCandidates.map((candidate) => {
            const key = `rollback-${target}-${candidate.release_id}`;
            return (
              <button
                key={candidate.release_id}
                type="button"
                disabled={busy !== null}
                title={deploymentLine(candidate)}
                className={QUIET_BUTTON}
                onClick={() => onRollback(candidate)}
              >
                {busy === key
                  ? t("publish.rollingBack")
                  : t("publish.rollback", { version: candidate.book_version.slice(0, 7) })}
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}

const CRITERIA = new Set(["citation_density", "section_structure", "sentence_length"]);

function criterionLabel(name: string): string {
  return CRITERIA.has(name)
    ? i18n.t(`publish.criterion.${name as "citation_density" | "section_structure" | "sentence_length"}`)
    : name;
}

const chapterList = (ids: string[]) =>
  ids.length > 0 ? i18n.t("publish.chapterList", { ids: ids.join(i18n.t("publish.chapterSeparator")) }) : "";

/**
 * 公開の条件（#321）：「公開」で上げるもの（テスト公開に出ている本のバージョン）の進み具合と機械の採点。
 * 見せるだけで、公開は止めない。気になるところ（脇に置いた章・仕上げ前・不合格の項目）は色を変える。
 */
function ConditionsList({ conditions }: { conditions: PreviewConditions }) {
  const { t } = useTranslation();
  const { progress } = conditions;
  const warn = "text-warning";
  return (
    <div
      role="region"
      aria-label={t("publish.conditions")}
      className="border-border text-foreground space-y-1 rounded-xl border p-3 text-[12.5px]"
    >
      <div className="text-foreground font-semibold">
        {t("publish.conditionsTitle", { version: conditions.book_version.slice(0, 7) })}
      </div>
      {progress.recorded ? (
        <>
          <div>
            {t("publish.gate", { count: progress.passed.length })}
            {progress.set_aside.length > 0 && (
              <span className={warn}>
                {t("publish.setAside", {
                  count: progress.set_aside.length,
                  list: chapterList(progress.set_aside),
                })}
              </span>
            )}
            {progress.unwritten.length > 0 && (
              <span className={warn}>
                {t("publish.unwritten", {
                  count: progress.unwritten.length,
                  list: chapterList(progress.unwritten),
                })}
              </span>
            )}
          </div>
          <div className={progress.finished ? "" : warn}>
            {t("publish.finished", { state: progress.finished ? t("publish.done") : t("publish.notYet") })}
          </div>
        </>
      ) : (
        <div className="text-muted-foreground">{t("publish.noProgress")}</div>
      )}
      <div>{t("publish.rubric", { rubric: conditions.rubric })}</div>
      <ul className="space-y-0.5 pl-3">
        {conditions.criteria.map((item) => (
          <li key={item.name} title={item.description} className={item.passed < item.graded ? warn : ""}>
            {t("publish.criterionLine", {
              name: criterionLabel(item.name),
              passed: item.passed,
              graded: item.graded,
            })}
            {item.average !== null && t("publish.average", { average: item.average.toFixed(2) })}
          </li>
        ))}
      </ul>
      <p className="text-muted-foreground text-[11.5px]">{t("publish.onlyShown")}</p>
    </div>
  );
}
