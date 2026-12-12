import { Globe } from "lucide-react";
import { useState } from "react";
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

const errorText = (caught: unknown) => (caught instanceof Error ? caught.message : String(caught));

/** 仕事の結果の一言を、中の URL（本の URL）だけリンクにして出す（#269） */
export function SummaryText({ text }: { text: string }) {
  const parts = text.split(/(https?:\/\/[^\s）。]+)/);
  return (
    <p>
      {parts.map((part, index) =>
        index % 2 === 1 ? (
          <a key={index} href={part} target="_blank" rel="noreferrer" className="font-mono text-cyan-300 underline">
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
  "min-w-0 flex-1 rounded-lg border border-white/10 bg-slate-950/60 px-2.5 py-1.5 font-mono text-[12.5px] text-slate-100 disabled:opacity-50";
const QUIET_BUTTON =
  "rounded-lg border border-white/10 px-3 py-1.5 text-[12.5px] text-slate-300 hover:bg-white/5 disabled:opacity-50";

/**
 * 公開（#74）：本のサイトを公開用の GitHub リポジトリに push し、Cloudflare Pages が出す。
 * テスト公開は preview ブランチ（確認用の URL）、公開は main ブランチ（本番の URL）。押したときだけ出す。
 * 公開は、テスト公開に出ているものを作り直さずに上げる。前に出したものに戻せる（#319）。
 * 全部の本で共通の「公開の設定」は、全体の設定（/settings）で変える（#360）。ここでは今の値を見せるだけ。
 */
export function PublishPanel({ book, onChange }: { book: Book; onChange: () => void }) {
  const { data: settings, error: settingsError } = usePublishSettings();

  const configured = !!settings?.repo_url;
  return (
    <div className="glass space-y-4 rounded-2xl p-5">
      <div className="flex items-center gap-3">
        <div className="grid h-10 w-10 place-items-center rounded-xl bg-cyan-400/10 text-cyan-300">
          <Globe size={20} />
        </div>
        <div className="flex-1">
          <div className="text-[15px] font-semibold text-slate-100">公開する</div>
          <div className="text-[12.5px] text-slate-400">
            テスト公開は確認用の URL に出し、確かめたものを「公開」で本番の URL
            に出します。ボタンを押したときだけ出ます。
          </div>
        </div>
      </div>
      {settingsError && <p className="text-[12px] text-rose-400">{settingsError}</p>}
      {settings && <SettingsSummary settings={settings} />}
      {/* 保存した名前が変わったら、欄を新しい名前で作り直す */}
      <SlugForm key={book.publish_slug} book={book} onChange={onChange} />
      <PublishButtons
        book={book}
        siteUrlSet={!!settings?.site_url}
        blocker={
          !configured
            ? "先に「Settings」の「公開の設定」で公開用リポジトリの URL を入れてください。"
            : !book.publish_slug
              ? "先に公開用の名前を決めてください。"
              : null
        }
      />
    </div>
  );
}

/** 公開の設定の今の値と、変える場所（全体の設定）へのリンク。 */
function SettingsSummary({ settings }: { settings: PublishSettings }) {
  return (
    <div className="text-muted-foreground flex items-center gap-3 text-[12.5px]">
      <div className="min-w-0 flex-1 space-y-0.5">
        <div className="truncate">
          公開用リポジトリ：
          <span className="font-mono text-slate-300">{settings.repo_url || "（まだ入れていません）"}</span>
        </div>
        <div className="truncate">
          サイト：
          <span className="font-mono text-slate-300">{settings.site_url || "（まだ入れていません）"}</span>
        </div>
      </div>
      <Link {...settingsLink()} className={QUIET_BUTTON}>
        公開の設定を変える
      </Link>
    </div>
  );
}

/** 全体の設定のページに置く「公開の設定」（全部の本で共通。#360）。 */
export function PublishSettingsPanel() {
  const { data: settings, error } = usePublishSettings();
  const store = useStore();
  const setSettings = (value: PublishSettings) => store(queryKeys.publishSettings(), value);
  return (
    <section aria-label="公開の設定" className="glass space-y-3 rounded-2xl p-4">
      <div className="flex items-center gap-3">
        <div className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-cyan-400/10 text-cyan-300">
          <Globe size={17} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-[14px] font-semibold text-slate-100">公開の設定</div>
          <div className="text-muted-foreground text-[12px]">
            全部の本で共通です。本ごとの公開は、本の「Releases」のページで行います。
          </div>
        </div>
      </div>
      {error && <p className="text-[12px] text-rose-400">{error}</p>}
      {settings && <SettingsForm settings={settings} onSaved={setSettings} />}
    </section>
  );
}

/** 公開の設定の欄。入れてあれば畳んでおく。 */
function SettingsForm({ settings, onSaved }: { settings: PublishSettings; onSaved: (value: PublishSettings) => void }) {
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
      <div className="flex items-center gap-3 text-[12.5px] text-slate-400">
        <div className="min-w-0 flex-1 space-y-0.5">
          <div className="truncate">
            公開用リポジトリ：<span className="font-mono text-slate-300">{settings.repo_url}</span>
          </div>
          <div className="truncate">
            サイト：
            <span className="font-mono text-slate-300">{settings.site_url || "（まだ入れていません）"}</span>
          </div>
        </div>
        <button type="button" className={QUIET_BUTTON} onClick={() => setOpen(true)}>
          公開の設定を変える
        </button>
      </div>
    );
  }
  return (
    <form
      className="space-y-2 rounded-xl border border-white/5 p-3"
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <label className="flex items-center gap-2 text-[12.5px] text-slate-400">
        <span className="w-40 shrink-0">公開用リポジトリの URL</span>
        <input
          aria-label="公開用リポジトリの URL"
          className={INPUT}
          value={draft.repo_url}
          disabled={busy}
          placeholder="https://github.com/<あなた>/<リポジトリ>.git"
          onChange={(event) => setDraft({ ...draft, repo_url: event.target.value })}
        />
      </label>
      <label className="flex items-center gap-2 text-[12.5px] text-slate-400">
        <span className="w-40 shrink-0">サイトの URL（任意）</span>
        <input
          aria-label="サイトの URL"
          className={INPUT}
          value={draft.site_url}
          disabled={busy}
          placeholder="https://<プロジェクト>.pages.dev"
          onChange={(event) => setDraft({ ...draft, site_url: event.target.value })}
        />
      </label>
      <p className="text-muted-foreground text-[11.5px]">
        サイトの URL は Cloudflare Pages のプロジェクトを作ると決まります。入れておくと、公開した本の URL を出します。
      </p>
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={busy || !draft.repo_url.trim()}
          className="rounded-lg bg-cyan-600 px-3 py-1.5 text-[12.5px] text-white disabled:opacity-50"
        >
          設定を保存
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
            やめる
          </button>
        )}
      </div>
      {error && <p className="text-[12px] text-rose-400">{error}</p>}
    </form>
  );
}

/** 本ごとの公開用の名前（URL のフォルダ名）。 */
function SlugForm({ book, onChange }: { book: Book; onChange: () => void }) {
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
      <label className="flex items-center gap-2 text-[12.5px] text-slate-400">
        <span className="w-40 shrink-0">公開用の名前（URL）</span>
        <input
          aria-label="公開用の名前"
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
          名前を保存
        </button>
      </label>
      <p className="text-muted-foreground mt-1 text-[11.5px]">
        英小文字・数字・ハイフンで決めます。公開した本の URL は「サイトの URL/この名前/」になります。
      </p>
      {error && <p className="mt-1 text-[12px] text-rose-400">{error}</p>}
    </form>
  );
}

const TARGET_LABELS: Record<PublishTarget, string> = { preview: "テスト公開", production: "公開" };
const ACTION_LABELS: Record<Deployment["action"], string> = {
  deploy: "作って出した",
  promote: "テスト公開から上げた",
  rollback: "戻した",
};

/** 出した 1 回を 1 行で：本のバージョン・いつ・どうやって。 */
function deploymentLine(deployment: Deployment) {
  return `本のバージョン ${deployment.book_version.slice(0, 7)}（${formatDateTime(deployment.finished_at)} に${
    ACTION_LABELS[deployment.action]
  }）`;
}

/**
 * テスト公開と公開のボタン、公開の先ごとに今出ているもの、戻すボタン、最後の結果（#319）。
 * テスト公開は本のバージョンからリリースを作って出し、公開はテスト公開に出ているリリースを作り直さずに上げる。
 */
function PublishButtons({ book, siteUrlSet, blocker }: { book: Book; siteUrlSet: boolean; blocker: string | null }) {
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

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={busy !== null || blocker !== null}
          className="rounded-lg border border-cyan-400/40 px-3.5 py-1.5 text-[13px] font-semibold text-cyan-200 hover:bg-cyan-400/10 disabled:opacity-50"
          onClick={() => void run("preview", () => api.publish(book.id, "preview"))}
        >
          {busy === "preview" ? "テスト公開しています…" : "テスト公開"}
        </button>
        <button
          type="button"
          disabled={busy !== null || blocker !== null || previewNow === null}
          className="rounded-lg bg-cyan-400/90 px-3.5 py-1.5 text-[13px] font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-50"
          onClick={() => void run("production", () => api.publish(book.id, "production"))}
        >
          {busy === "production" ? "公開しています…" : "公開"}
        </button>
        {busy && (
          <span className="text-muted-foreground text-[12px]">push が終わるまで、数十秒から数分かかります。</span>
        )}
      </div>
      {blocker && <p className="text-muted-foreground text-[12px]">{blocker}</p>}
      {!blocker && (
        <p className="text-muted-foreground text-[11.5px]">
          {previewNow
            ? `「公開」は、テスト公開に出ているもの（${deploymentLine(previewNow)}）を作り直さずに本番に出します。`
            : "「公開」は、先に「テスト公開」で出して確かめてから押せます。テスト公開で見たものを、そのまま本番に出します。"}
        </p>
      )}
      {conditions?.preview && !blocker && <ConditionsList conditions={conditions.preview} />}
      {deployments && !blocker && (
        <ul
          aria-label="公開の先ごとの今の中身"
          className="space-y-2 rounded-xl border border-white/5 p-3 text-[12.5px]"
        >
          {deployments.environments.map((item) => (
            <li key={item.target} className="space-y-1">
              <div className="text-slate-300">
                <span className="mr-2 font-semibold">{TARGET_LABELS[item.target]}</span>
                {item.current ? (
                  deploymentLine(item.current)
                ) : (
                  <span className="text-muted-foreground">まだ出していません</span>
                )}
              </div>
              {item.rollback_candidates.length > 0 && (
                <div className="text-muted-foreground flex flex-wrap items-center gap-1.5 pl-2 text-[11.5px]">
                  前に出したものに戻す：
                  {item.rollback_candidates.map((candidate) => {
                    const key = `rollback-${item.target}-${candidate.release_id}`;
                    return (
                      <button
                        key={candidate.release_id}
                        type="button"
                        disabled={busy !== null}
                        title={deploymentLine(candidate)}
                        className={QUIET_BUTTON}
                        onClick={() => void run(key, () => api.rollback(book.id, item.target, candidate.release_id))}
                      >
                        {busy === key ? "戻しています…" : `${candidate.book_version.slice(0, 7)} に戻す`}
                      </button>
                    );
                  })}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {error && <p className="text-[12px] whitespace-pre-wrap text-rose-400">{error}</p>}
      {summary !== null && (
        <div className="rounded-xl border border-white/5 p-3 text-[12.5px] text-slate-300">
          <SummaryText text={summary} />
          {!summary.includes("http") && !summary.includes("何もしませんでした") && (
            <p className="text-muted-foreground mt-1">
              {siteUrlSet
                ? "テスト公開の URL は、サイトの URL が *.pages.dev のときだけ出せます。"
                : "サイトの URL を「Settings」の「公開の設定」に入れると、ここに本の URL を出します。"}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

const CRITERION_LABELS: Record<string, string> = {
  citation_density: "出典の密度",
  section_structure: "節の見出し",
  sentence_length: "一文の長さ",
};

const chapterList = (ids: string[]) => (ids.length > 0 ? `（${ids.join("・")}）` : "");

/**
 * 公開の条件（#321）：「公開」で上げるもの（テスト公開に出ている本のバージョン）の進み具合と機械の採点。
 * 見せるだけで、公開は止めない。気になるところ（脇に置いた章・仕上げ前・不合格の項目）は色を変える。
 */
function ConditionsList({ conditions }: { conditions: PreviewConditions }) {
  const { progress } = conditions;
  const warn = "text-amber-300";
  return (
    <div
      role="region"
      aria-label="公開の条件"
      className="space-y-1 rounded-xl border border-white/5 p-3 text-[12.5px] text-slate-300"
    >
      <div className="font-semibold text-slate-200">
        「公開」で上げるもの（本のバージョン {conditions.book_version.slice(0, 7)}）の条件
      </div>
      {progress.recorded ? (
        <>
          <div>
            関門：合格 {progress.passed.length} 章
            {progress.set_aside.length > 0 && (
              <span className={warn}>
                ・脇に置いた章 {progress.set_aside.length}
                {chapterList(progress.set_aside)}
              </span>
            )}
            {progress.unwritten.length > 0 && (
              <span className={warn}>
                ・まだ書いていない章 {progress.unwritten.length}
                {chapterList(progress.unwritten)}
              </span>
            )}
          </div>
          <div className={progress.finished ? "" : warn}>仕上げ：{progress.finished ? "済み" : "まだ"}</div>
        </>
      ) : (
        <div className="text-muted-foreground">このバージョンには進み具合の記録がありません。</div>
      )}
      <div>機械の採点（{conditions.rubric}）：</div>
      <ul className="space-y-0.5 pl-3">
        {conditions.criteria.map((item) => (
          <li key={item.name} title={item.description} className={item.passed < item.graded ? warn : ""}>
            {CRITERION_LABELS[item.name] ?? item.name}：合格 {item.passed} / {item.graded} 章
            {item.average !== null && `（平均 ${item.average.toFixed(2)}）`}
          </li>
        ))}
      </ul>
      <p className="text-muted-foreground text-[11.5px]">見せるだけで、「公開」は止めません。</p>
    </div>
  );
}
