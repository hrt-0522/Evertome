import { useTranslation } from "react-i18next";
import type { BookSummary } from "../api/models";
import { PublishPanel } from "../components/book/PublishPanel";
import { SECTION_LABELS } from "../lib/router";

/**
 * 公開（#360・#547、docs/design/ui.md 2 節「届ける」）：公開の先の設定と、テスト公開・公開（本番）のカード。
 * 外に出す操作だけをここに集める。バージョンの記録の一覧は Changelog、控えは本の設定に置く。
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
    </div>
  );
}
