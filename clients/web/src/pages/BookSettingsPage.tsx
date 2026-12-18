import { SourceSettings } from "../components/book/Sources";
import { useTranslation } from "react-i18next";
import { useNavigate } from "@tanstack/react-router";
import { Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { api } from "../api/client";
import type { BookSummary } from "../api/models";
import { BackupPanel } from "../components/book/BackupPanel";
import { DeleteBookDialog } from "../components/book/DeleteBookDialog";
import { Button } from "../components/ui/button";
import { ENGLISH_NAME_PATTERN, englishNameRule } from "../lib/bookId";
import { SECTION_LABELS } from "../lib/router";

/**
 * 本の設定（#360、docs/design/ui.md 2 節）：名前・ID（フォルダ名）・コードの検証・控え（#547）・本を消す。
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
        <h1 className="text-foreground text-xl font-semibold">{SECTION_LABELS.bookSettings}</h1>
        <p className="text-muted-foreground font-mono text-[11px]">{book.root}</p>
      </div>
      <SettingsSection title={t("bookSettings.name")}>
        <BookTitle bookId={book.id} name={book.name} etag={summary.etag} onChange={reload} />
      </SettingsSection>
      <SettingsSection title={t("bookSettings.id")}>
        {ENGLISH_NAME_PATTERN.test(book.id) ? (
          <p className="text-foreground text-[13px]">
            <span className="font-mono">{book.id}</span>
            <span className="text-muted-foreground mt-0.5 block text-[12px]">{t("bookSettings.idAbout")}</span>
          </p>
        ) : (
          <BookIdMigration bookId={book.id} suggestion={book.publish_slug} etag={summary.etag} />
        )}
      </SettingsSection>
      <SourceSettings key={book.id} settings={summary.settings} bookId={book.id} reload={reload} />
      <SettingsSection title={t("bookSettings.verify")}>
        <VerifyCodeToggle
          bookId={book.id}
          enabled={!!summary.settings?.verify_code}
          domains={summary.settings?.verify_domains ?? []}
          etag={summary.settings.etag}
          onChange={reload}
        />
      </SettingsSection>
      <SettingsSection title={t("bookSettings.backup")}>
        <BackupPanel book={book} />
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
      <h2 className={`text-[13px] font-semibold ${danger ? "text-destructive" : "text-foreground"}`}>{title}</h2>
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
          <span className="text-foreground text-[15px]">{name}</span>
          <button
            type="button"
            className="border-input text-foreground hover:bg-secondary rounded border px-2 py-0.5 text-[12px]"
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
            className="border-input bg-input-surface text-foreground min-w-0 flex-1 rounded border px-2 py-1 text-[15px]"
            value={draft}
            disabled={busy}
            autoFocus
            onChange={(event) => setDraft(event.target.value)}
          />
          <button
            type="submit"
            disabled={busy || !draft.trim()}
            className="bg-primary text-foreground rounded px-3 py-1 text-[13px] disabled:opacity-50"
          >
            {t("bookSettings.save")}
          </button>
          <button
            type="button"
            disabled={busy}
            className="border-input text-foreground rounded border px-3 py-1 text-[13px]"
            onClick={() => {
              setDraft(null);
              setError(null);
            }}
          >
            {t("bookSettings.cancel")}
          </button>
        </form>
      )}
      {error && <p className="text-destructive mt-1 text-[12px]">{error}</p>}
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
      <p className="text-foreground text-[13px]">{t("bookSettings.idNotice", { id: bookId })}</p>
      <p className="text-muted-foreground mt-1 text-[12px]">{t("bookSettings.idMove")}</p>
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
          className="border-input bg-input-surface text-foreground min-w-0 flex-1 rounded border px-2 py-1 font-mono text-[13px]"
        />
        <button
          type="submit"
          disabled={busy || !valid}
          className="bg-primary text-foreground rounded px-3 py-1 text-[13px] disabled:opacity-50"
        >
          {busy ? t("bookSettings.moving") : t("bookSettings.move")}
        </button>
      </form>
      {text && !valid && <p className="text-warning mt-1 text-[12px]">{englishNameRule()}</p>}
      {error && <p className="text-destructive mt-1 text-[12px]">{error}</p>}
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
      <label className="text-foreground flex cursor-pointer items-start gap-3 text-[13px]">
        <input
          type="checkbox"
          data-verify-code
          className="accent-primary mt-0.5"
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
    <div className="text-muted-foreground mt-3 space-y-1 pl-7 text-[12px]">
      <label className="block" htmlFor={`verify-domains-${bookId}`}>
        {t("bookSettings.domains")}
      </label>
      <textarea
        id={`verify-domains-${bookId}`}
        data-verify-domains
        rows={Math.max(2, text.split("\n").length)}
        className="border-input bg-input-surface text-foreground w-full rounded border px-2 py-1 font-mono text-[12px]"
        value={text}
        disabled={busy}
        onChange={(event) => setDraft(event.target.value)}
      />
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={busy || draft === null || draft === saved}
          className="bg-primary text-foreground rounded px-3 py-1 text-[12px] disabled:opacity-50"
          onClick={() => void save()}
        >
          {t("bookSettings.save")}
        </button>
        {error && <span className="text-destructive">{error}</span>}
      </div>
    </div>
  );
}
