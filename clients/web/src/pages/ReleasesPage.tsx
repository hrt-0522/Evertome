import { useTranslation } from "react-i18next";
import type { BookSummary } from "../api/models";
import { PublishPanel } from "../components/book/PublishPanel";
import { VersionHistoryPanel } from "../components/book/VersionHistoryPanel";
import { SECTION_LABELS } from "../lib/router";

/**
 * 公開（#360、docs/design/ui.md 2 節「届ける」）：テスト公開・公開・戻すと、本のバージョンの記録と控え。
 * 本を読む・書き出し・採点は「成果物」に置き、外に出す操作だけをここに集める。
 */
export function ReleasesPage({ summary, reload }: { summary: BookSummary; reload: () => void }) {
  const { t } = useTranslation();
  const { book } = summary;
  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div>
        <h1 className="text-foreground text-[22px] font-semibold">{SECTION_LABELS.releases}</h1>
        <p className="text-muted-foreground mt-1 text-[13px]">{t("releases.about")}</p>
      </div>
      <PublishPanel book={book} onChange={reload} />
      <VersionHistoryPanel book={book} />
    </div>
  );
}
