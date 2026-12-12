import { useTranslation } from "react-i18next";
import { useNavigate } from "@tanstack/react-router";
import { Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { api } from "../api/client";
import type { BookSummary } from "../api/models";
import { DeleteBookDialog } from "../components/book/DeleteBookDialog";
import { Button } from "../components/ui/button";
import { ENGLISH_NAME_PATTERN, englishNameRule } from "../lib/bookId";
import { SECTION_LABELS } from "../lib/router";

/**
 * 本の設定（#360、docs/design/ui.md 2 節）：名前・ID（フォルダ名）・コードの検証・データの置き場・本を消す。
 * 本の概要には、本をつくる流れだけを置き、変えることの少ない設定はここに集める。
 */
export function BookSettingsPage({ summary, reload }: { summary: BookSummary; reload: () => void }) {
  const { t } = useTranslation();
  const { book } = summary;
  const navigate = useNavigate();
  const [deleting, setDeleting] = useState(false);
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">{SECTION_LABELS.bookSettings}</h1>
        <p className="text-muted-foreground font-mono text-[11px]">{book.root}</p>
      </div>
      <SettingsSection title={t("bookSettings.name")}>
        <BookTitle bookId={book.id} name={book.name} etag={summary.etag} onChange={reload} />
      </SettingsSection>
      <SettingsSection title={t("bookSettings.id")}>
        {ENGLISH_NAME_PATTERN.test(book.id) ? (
          <p className="text-[13px] text-slate-300">
            <span className="font-mono">{book.id}</span>
            <span className="text-muted-foreground mt-0.5 block text-[12px]">{t("bookSettings.idAbout")}</span>
          </p>
        ) : (
          <BookIdMigration bookId={book.id} suggestion={book.publish_slug} etag={summary.etag} />
        )}
      </SettingsSection>
      <SettingsSection title={t("bookSettings.verify")}>
        <VerifyCodeToggle
          bookId={book.id}
          enabled={!!summary.settings?.verify_code}
          domains={summary.settings?.verify_domains ?? []}
          etag={summary.settings.etag}
          onChange={reload}
        />
      </SettingsSection>
      <SettingsSection title={t("bookSettings.delete")} danger>
        <div className="flex flex-wrap items-center gap-3">
          <p className="text-muted-foreground min-w-0 flex-1 text-[12px]">{t("bookSettings.deleteAbout")}</p>
          <Button type="button" variant="destructive" onClick={() => setDeleting(true)}>
            <Trash2 /> {t("deleteBook.title")}
          </Button>
        </div>
        {deleting && (
          <DeleteBookDialog
            book={book}
            onClose={() => setDeleting(false)}
            onDeleted={() => void navigate({ to: "/books" })}
          />
        )}
      </SettingsSection>
    </div>
  );
}

/** 設定の 1 つの区切り。見出しを付け、読み上げでも区切りとして分かるようにする。 */
function SettingsSection({ title, danger, children }: { title: string; danger?: boolean; children: ReactNode }) {
  return (
    <section
      aria-label={title}
      className={`glass space-y-2 rounded-2xl px-4 py-3 ${danger ? "ring-destructive/40 ring-1" : ""}`}
    >
      <h2 className={`text-[13px] font-semibold ${danger ? "text-destructive" : "text-slate-200"}`}>{title}</h2>
      {children}
    </section>
  );
}

/** 本の名前と、名前を変える欄（#72）。変わるのは画面に出す名前だけで、ID（フォルダ名）と URL は変えない。 */
function BookTitle(props: { bookId: string; name: string; etag: string; onChange: () => void }) {
  const { t } = useTranslation();
  const { bookId, name, etag, onChange } = props;
  const [draft, setDraft] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    if (draft === null) return;
    setBusy(true);
    setError(null);
    try {
      await api.renameBook(bookId, draft, etag);
      setDraft(null);
      onChange();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      {draft === null ? (
        <div className="flex items-center gap-3">
          <span className="text-[15px] text-slate-100">{name}</span>
          <button
            type="button"
            className="rounded border border-slate-700 px-2 py-0.5 text-[12px] text-slate-300 hover:bg-slate-800"
            onClick={() => setDraft(name)}
          >
            {t("bookSettings.rename")}
          </button>
        </div>
      ) : (
        <form
          className="flex items-center gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            void save();
          }}
        >
          <input
            aria-label={t("bookSettings.bookName")}
            className="min-w-0 flex-1 rounded border border-slate-600 bg-slate-900 px-2 py-1 text-[15px] text-slate-100"
            value={draft}
            disabled={busy}
            autoFocus
            onChange={(event) => setDraft(event.target.value)}
          />
          <button
            type="submit"
            disabled={busy || !draft.trim()}
            className="rounded bg-cyan-600 px-3 py-1 text-[13px] text-white disabled:opacity-50"
          >
            {t("bookSettings.save")}
          </button>
          <button
            type="button"
            disabled={busy}
            className="rounded border border-slate-700 px-3 py-1 text-[13px] text-slate-300"
            onClick={() => {
              setDraft(null);
              setError(null);
            }}
          >
            {t("bookSettings.cancel")}
          </button>
        </form>
      )}
      {error && <p className="mt-1 text-[12px] text-rose-400">{error}</p>}
    </div>
  );
}

/**
 * 題から作ったフォルダ名（#207 より前の本。例：LLM_入門）を、英語の名前に移す欄。
 * フォルダ名が英語の名前の決まりに合わない本にだけ出す。本ごとの git・控えのリポジトリ・公開用の名前は
 * そのままで、前の ID の URL でも開ける。移したら新しい URL に移る。
 */
function BookIdMigration({ bookId, suggestion, etag }: { bookId: string; suggestion: string; etag: string }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [draft, setDraft] = useState(suggestion);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const text = draft.trim();
  const valid = ENGLISH_NAME_PATTERN.test(text);

  const move = async () => {
    setBusy(true);
    setError(null);
    try {
      const moved = await api.changeBookId(bookId, text, etag);
      void navigate({ to: "/books/$bookId/settings", params: { bookId: moved.id } });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <p className="text-[13px] text-slate-200">{t("bookSettings.idNotice", { id: bookId })}</p>
      <p className="mt-1 text-[12px] text-slate-400">{t("bookSettings.idMove")}</p>
      <form
        className="mt-2 flex items-center gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          if (valid && !busy) void move();
        }}
      >
        <input
          aria-label={t("bookSettings.idTarget")}
          value={draft}
          disabled={busy}
          placeholder={t("bookSettings.idPlaceholder")}
          onChange={(event) => setDraft(event.target.value)}
          className="min-w-0 flex-1 rounded border border-slate-600 bg-slate-900 px-2 py-1 font-mono text-[13px] text-slate-100"
        />
        <button
          type="submit"
          disabled={busy || !valid}
          className="rounded bg-cyan-600 px-3 py-1 text-[13px] text-white disabled:opacity-50"
        >
          {busy ? t("bookSettings.moving") : t("bookSettings.move")}
        </button>
      </form>
      {text && !valid && <p className="mt-1 text-[12px] text-amber-300">{englishNameRule()}</p>}
      {error && <p className="mt-1 text-[12px] text-rose-400">{error}</p>}
    </div>
  );
}

/** 章のコードを、検証役がサンドボックスで動かして確かめるか（book.json の verify_code。#68）。 */
function VerifyCodeToggle({
  bookId,
  enabled,
  domains,
  etag,
  onChange,
}: {
  bookId: string;
  enabled: boolean;
  domains: string[];
  etag: string; // 本の設定を読んだときの印（ほかで直されていたら断られる。#144）
  onChange: () => void;
}) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  // 押した値（読み直しが届くまで前の値に戻ってちらつかないよう、押したあとはこちらを出す）
  const [pending, setPending] = useState<boolean | null>(null);
  const checked = pending ?? enabled;
  return (
    <div>
      <label className="flex cursor-pointer items-start gap-3 text-[13px] text-slate-200">
        <input
          type="checkbox"
          data-verify-code
          className="mt-0.5 accent-cyan-400"
          checked={checked}
          disabled={busy}
          onChange={async (event) => {
            const next = event.target.checked;
            setBusy(true);
            setPending(next);
            try {
              await api.updateSettings(bookId, { verify_code: next }, etag);
              onChange(); // 読み直しが届くまで、押した値（pending）を出し続ける
            } catch {
              setPending(null);
            } finally {
              setBusy(false);
            }
          }}
        />
        <span>
          {t("bookSettings.verifyCode")}
          <span className="text-muted-foreground mt-0.5 block text-[12px]">{t("bookSettings.verifyAbout")}</span>
        </span>
      </label>
      {checked && <VerifyDomains bookId={bookId} domains={domains} etag={etag} onChange={onChange} />}
    </div>
  );
}

/** 検証役が取りに行ってよいデータの置き場（学習データの配布元など。#91）。 */
function VerifyDomains({
  bookId,
  domains,
  etag,
  onChange,
}: {
  bookId: string;
  domains: string[];
  etag: string;
  onChange: () => void;
}) {
  const { t } = useTranslation();
  const saved = domains.join("\n");
  const [draft, setDraft] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const text = draft ?? saved;
  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.updateSettings(bookId, { verify_domains: text.split(/[\s,\u3001]+/).filter(Boolean) }, etag);
      setDraft(null);
      onChange();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="mt-3 space-y-1 pl-7 text-[12px] text-slate-400">
      <label className="block" htmlFor={`verify-domains-${bookId}`}>
        {t("bookSettings.domains")}
      </label>
      <textarea
        id={`verify-domains-${bookId}`}
        data-verify-domains
        rows={Math.max(2, text.split("\n").length)}
        className="w-full rounded border border-slate-600 bg-slate-900 px-2 py-1 font-mono text-[12px] text-slate-100"
        value={text}
        disabled={busy}
        onChange={(event) => setDraft(event.target.value)}
      />
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={busy || draft === null || draft === saved}
          className="rounded bg-cyan-600 px-3 py-1 text-[12px] text-white disabled:opacity-50"
          onClick={() => void save()}
        >
          {t("bookSettings.save")}
        </button>
        {error && <span className="text-rose-400">{error}</span>}
      </div>
    </div>
  );
}
