import { useTranslation } from "react-i18next";
import { Trash2 } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import type { BookSummary } from "../../api/models";
import { Alert, AlertDescription } from "../ui/alert";
import { Button } from "../ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "../ui/dialog";
import { Input } from "../ui/input";

/** 本を消す：本のフォルダを books/.trash/ に移す（消さないので、フォルダを戻せば元どおり）。
 *  間違えて押さないよう、本のフォルダ名を入れるまで移すボタンを押せない。 */
export function DeleteBookDialog({
  book,
  onClose,
  onDeleted,
}: {
  book: BookSummary["book"];
  onClose: () => void;
  onDeleted: () => void;
}) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canDelete = typed === book.id && !busy;

  async function moveToTrash() {
    setBusy(true);
    setError(null);
    try {
      await api.deleteBook(book.id);
      onDeleted();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  }

  // 閉じ込め・Escape・外を押して閉じるは、部品（Dialog）に任せる（#370、ADR 0051）
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Trash2 size={18} className="text-destructive" />
            {t("deleteBook.title")}
          </DialogTitle>
          <DialogDescription>{t("deleteBook.about", { name: book.name })}</DialogDescription>
        </DialogHeader>
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            if (canDelete) void moveToTrash();
          }}
        >
          <label className="block">
            <span className="text-muted-foreground mb-1 block text-[12px]">
              {t("deleteBook.confirmBefore")}
              <span className="text-foreground font-mono">{book.id}</span>
              {t("deleteBook.confirmAfter")}
            </span>
            <Input autoFocus value={typed} onChange={(event) => setTyped(event.target.value)} className="font-mono" />
          </label>
          {error && (
            <Alert variant="destructive">
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={onClose}>
              {t("deleteBook.cancel")}
            </Button>
            <Button type="submit" variant="destructive" disabled={!canDelete}>
              {busy ? t("deleteBook.moving") : t("deleteBook.move")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
