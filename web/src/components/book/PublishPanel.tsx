import { Globe } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../../api/client";
import type { Book, PublishResult, PublishSettings, PublishTarget } from "../../api/types";

const errorText = (caught: unknown) => (caught instanceof Error ? caught.message : String(caught));

const INPUT =
  "min-w-0 flex-1 rounded-lg border border-white/10 bg-slate-950/60 px-2.5 py-1.5 font-mono text-[12.5px] text-slate-100 disabled:opacity-50";
const QUIET_BUTTON =
  "rounded-lg border border-white/10 px-3 py-1.5 text-[12.5px] text-slate-300 hover:bg-white/5 disabled:opacity-50";

/**
 * 公開（#74）：本のサイトを公開用の GitHub リポジトリに push し、Cloudflare Pages が出す。
 * テスト公開は preview ブランチ（確認用の URL）、公開は main ブランチ（本番の URL）。押したときだけ出す。
 */
export function PublishPanel({ book, onChange }: { book: Book; onChange: () => void }) {
  const [settings, setSettings] = useState<PublishSettings | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);

  useEffect(() => {
    api
      .publishSettings()
      .then(setSettings)
      .catch((caught) => setSettingsError(errorText(caught)));
  }, []);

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
            テスト公開は確認用の URL に、公開は本番の URL に出します。ボタンを押したときだけ出ます。
          </div>
        </div>
      </div>
      {settingsError && <p className="text-[12px] text-rose-400">{settingsError}</p>}
      {settings && <SettingsForm settings={settings} onSaved={setSettings} />}
      {/* 保存した名前が変わったら、欄を新しい名前で作り直す */}
      <SlugForm key={book.publish_slug} book={book} onChange={onChange} />
      <PublishButtons
        book={book}
        siteUrlSet={!!settings?.site_url}
        blocker={
          !configured
            ? "先に「公開の設定」で公開用リポジトリの URL を入れてください。"
            : !book.publish_slug
              ? "先に公開用の名前を決めてください。"
              : null
        }
      />
    </div>
  );
}

/** 公開の設定（全部の本で共通）。入れてあれば畳んでおく。 */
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
      <div className="text-[13px] font-semibold text-slate-200">公開の設定（全部の本で共通）</div>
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
      <p className="text-[11.5px] text-slate-500">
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

  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.updateSettings(book.id, { publish_slug: draft });
      onChange();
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
      <p className="mt-1 text-[11.5px] text-slate-500">
        英小文字・数字・ハイフンで決めます。公開した本の URL は「サイトの URL/この名前/」になります。
      </p>
      {error && <p className="mt-1 text-[12px] text-rose-400">{error}</p>}
    </form>
  );
}

/** テスト公開と公開のボタン、最後の結果。 */
function PublishButtons({ book, siteUrlSet, blocker }: { book: Book; siteUrlSet: boolean; blocker: string | null }) {
  const [busy, setBusy] = useState<PublishTarget | null>(null);
  const [result, setResult] = useState<PublishResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const publish = async (target: PublishTarget) => {
    setBusy(target);
    setError(null);
    setResult(null);
    try {
      setResult(await api.publish(book.id, target));
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={busy !== null || blocker !== null}
          className="rounded-lg border border-cyan-400/40 px-3.5 py-1.5 text-[13px] font-semibold text-cyan-200 hover:bg-cyan-400/10 disabled:opacity-50"
          onClick={() => void publish("preview")}
        >
          {busy === "preview" ? "テスト公開しています…" : "テスト公開"}
        </button>
        <button
          type="button"
          disabled={busy !== null || blocker !== null}
          className="rounded-lg bg-cyan-400/90 px-3.5 py-1.5 text-[13px] font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-50"
          onClick={() => void publish("production")}
        >
          {busy === "production" ? "公開しています…" : "公開"}
        </button>
        {busy && <span className="text-[12px] text-slate-500">push が終わるまで、数十秒から数分かかります。</span>}
      </div>
      {blocker && <p className="text-[12px] text-slate-500">{blocker}</p>}
      {error && <p className="text-[12px] whitespace-pre-wrap text-rose-400">{error}</p>}
      {result && (
        <div className="rounded-xl border border-white/5 p-3 text-[12.5px] text-slate-300">
          {result.changed ? (
            <p>
              {result.target_label}しました（{result.branch} ブランチ、commit{" "}
              <span className="font-mono">{result.commit?.slice(0, 7)}</span>）。Cloudflare Pages が出し終わるまで、1〜2
              分かかります。
            </p>
          ) : (
            <p>前に出したものと中身が同じなので、何もしませんでした（{result.branch} ブランチ）。</p>
          )}
          {result.url ? (
            <a
              href={result.url}
              target="_blank"
              rel="noreferrer"
              className="mt-1 inline-block font-mono text-cyan-300 underline"
            >
              {result.url}
            </a>
          ) : (
            <p className="mt-1 text-slate-500">
              {siteUrlSet
                ? "テスト公開の URL は、サイトの URL が *.pages.dev のときだけ出せます。"
                : "サイトの URL を「公開の設定」に入れると、ここに本の URL を出します。"}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
