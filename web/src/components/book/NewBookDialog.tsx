import { FlaskConical, FolderPlus } from "lucide-react";
import { useState } from "react";
import { api } from "../../api/client";
import { ENGLISH_NAME_PATTERN, ENGLISH_NAME_RULE } from "../../lib/bookId";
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
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [simulate, setSimulate] = useState(false);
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
      const summary = await api.createBook({ name: name.trim(), slug: slugText, simulate });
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
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <FolderPlus size={18} className="text-primary" />
            新しい本
          </DialogTitle>
        </DialogHeader>
        {backupError ? (
          <div className="space-y-4">
            <div className="rounded-lg bg-amber-400/10 px-3 py-2 text-[12.5px] whitespace-pre-wrap text-amber-200">
              本は作りましたが、控えのリポジトリを作れませんでした：{backupError.message}
            </div>
            <p className="text-[12px] text-slate-400">
              直したあと、成果物のページの「バージョンの記録」から「控えのリポジトリを作る」でもう一度作れます。
            </p>
            <DialogFooter>
              <Button type="button" onClick={() => openIntake(backupError.bookId)}>
                要件定義へ進む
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
              <span className="mb-1 block text-[12px] text-slate-400">題（仮でよい。要件定義で変えられます）</span>
              <Input
                autoFocus
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder="例：DevOps 入門"
              />
            </label>
            <label className="block">
              <span className="mb-1 block text-[12px] text-slate-400">
                英語の名前（フォルダ名・公開用の名前。英小文字・数字・ハイフン）
              </span>
              <Input
                value={slug}
                onChange={(event) => setSlug(event.target.value)}
                placeholder="例：devops"
                aria-label="英語の名前"
                className="font-mono"
              />
              <span className="text-muted-foreground mt-1 block text-[11px]">
                {slugText && !slugValid
                  ? ENGLISH_NAME_RULE
                  : simulate && !slugText
                    ? "作り物の本は、なくてもかまいません（フォルダ名は道具が付けます）。控えのリポジトリは作りません。"
                    : `books/${slugText || "<名前>"}/ に作ります。作ったあとは変えません。公開した本の URL のフォルダ名になり、` +
                      (simulate
                        ? "作り物の本なので控えのリポジトリは作りません。"
                        : `GitHub に非公開の控えのリポジトリ book-${slugText || "<名前>"} を作ります。`)}
              </span>
            </label>
            <label className="flex items-start gap-2 text-[13px] text-slate-300">
              <input
                type="checkbox"
                checked={simulate}
                onChange={(event) => setSimulate(event.target.checked)}
                className="mt-0.5 accent-amber-400"
              />
              <span>
                <span className="inline-flex items-center gap-1">
                  <FlaskConical size={12} className="text-amber-300" /> 作り物で動かす
                </span>
                <span className="text-muted-foreground block text-[12px]">
                  利用枠を使わず、画面と流れだけを試します。
                </span>
              </span>
            </label>
            {error && (
              <Alert variant="destructive">
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}
            <DialogFooter>
              <Button type="button" variant="ghost" onClick={onClose}>
                やめる
              </Button>
              <Button type="submit" disabled={!canCreate}>
                {busy ? "作っています…" : "作って要件定義へ"}
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
