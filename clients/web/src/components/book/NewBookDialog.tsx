import { Sources } from "./Sources";
import type { Schemas } from "../../api/models";
import { useTranslation } from "react-i18next";
import { FlaskConical, FolderPlus } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import { ENGLISH_NAME_PATTERN, englishNameRule } from "../../lib/bookId";
import { useNavigate } from "@tanstack/react-router";
import { intakeLink } from "../../lib/router";
import { Alert, AlertDescription } from "../ui/alert";
import { Button } from "../ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "../ui/dialog";
import { Input } from "../ui/input";

/**
 * 新しい本：題と英語の名前を決めると、books/<英語の名前>/ にその本のフォルダを作る（#207）。
 * 題（日本語でよい）とフォルダ名は分ける。英語の名前は本の ID・公開用の名前（URL）になり、
 * GitHub に控えのリポジトリ book-<名前> も作る（#100）。
 * 作ったら要件定義へ進む。控えのリポジトリを作れなかったときは、理由を見せてから進む。
 */
export function NewBookDialog({ onClose }: { onClose: () => void }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [simulate, setSimulate] = useState(false);
  const [sources, setSources] = useState<Schemas["Policy"] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // 本は作れたが、控えのリポジトリを作れなかったとき：その理由と、作った本
  const [backupError, setBackupError] = useState<{ bookId: string; message: string } | null>(null);

  const slugText = slug.trim();
  const slugValid = ENGLISH_NAME_PATTERN.test(slugText);
  const canCreate = name.trim() !== "" && (simulate ? slugText === "" || slugValid : slugValid) && !busy;

  const openIntake = (bookId: string) => {
    void navigate(intakeLink(bookId));
    onClose();
  };

  async function create() {
    setBusy(true);
    setError(null);
    try {
      const summary = await api.createBook({ name: name.trim(), slug: slugText, sources, simulate });
      if (summary.backup_error) setBackupError({ bookId: summary.book.id, message: summary.backup_error });
      else openIntake(summary.book.id);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  }

  // 閉じ込め・Escape・外を押して閉じるは、部品（Dialog）に任せる（#370、ADR 0051）
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <FolderPlus size={18} className="text-primary" />
            {t("newBook.title")}
          </DialogTitle>
        </DialogHeader>
        {backupError ? (
          <div className="space-y-4">
            <div className="bg-warning/10 text-warning rounded-lg px-3 py-2 text-[12.5px] whitespace-pre-wrap">
              {t("newBook.backupFailed", { message: backupError.message })}
            </div>
            <p className="text-muted-foreground text-[12px]">{t("newBook.backupRetry")}</p>
            <DialogFooter>
              <Button type="button" onClick={() => openIntake(backupError.bookId)}>
                {t("newBook.toRequirements")}
              </Button>
            </DialogFooter>
          </div>
        ) : (
          <form
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              if (canCreate) void create();
            }}
          >
            <label className="block">
              <span className="text-muted-foreground mb-1 block text-[12px]">{t("newBook.name")}</span>
              <Input
                autoFocus
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder={t("newBook.namePlaceholder")}
              />
            </label>
            <label className="block">
              <span className="text-muted-foreground mb-1 block text-[12px]">{t("newBook.slug")}</span>
              <Input
                value={slug}
                onChange={(event) => setSlug(event.target.value)}
                placeholder={t("newBook.slugPlaceholder")}
                aria-label={t("newBook.slugLabel")}
                className="font-mono"
              />
              <span className="text-muted-foreground mt-1 block text-[11px]">
                {slugText && !slugValid
                  ? englishNameRule()
                  : simulate && !slugText
                    ? t("newBook.simulatedNoSlug")
                    : t("newBook.where", { slug: slugText || t("newBook.slugPlaceholderName") }) +
                      (simulate
                        ? t("newBook.simulatedNoBackup")
                        : t("newBook.backupRepo", { slug: slugText || t("newBook.slugPlaceholderName") }))}
              </span>
            </label>
            <label className="text-foreground flex items-start gap-2 text-[13px]">
              <input
                type="checkbox"
                checked={simulate}
                onChange={(event) => setSimulate(event.target.checked)}
                className="accent-warning mt-0.5"
              />
              <span>
                <span className="inline-flex items-center gap-1">
                  <FlaskConical size={12} className="text-warning" /> {t("newBook.simulate")}
                </span>
                <span className="text-muted-foreground block text-[12px]">{t("newBook.simulateAbout")}</span>
              </span>
            </label>
            <Sources value={sources} onChange={setSources} />
            {error && (
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}
            <DialogFooter>
              <Button type="button" variant="ghost" onClick={onClose}>
                {t("newBook.cancel")}
              </Button>
              <Button type="submit" disabled={!canCreate}>
                {busy ? t("newBook.creating") : t("newBook.create")}
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
