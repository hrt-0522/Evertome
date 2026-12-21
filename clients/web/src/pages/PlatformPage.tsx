import { ExperimentForm } from "../components/platform/ExperimentForm";
import { Link } from "@tanstack/react-router";
import {
  ArrowRight,
  BookOpen,
  ClipboardCheck,
  ListTree,
  Rocket,
  Activity,
  Sparkles,
  type LucideIcon,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { useBooks } from "../api/hooks";
import { EmptyState } from "../components/ui/EmptyState";
import { PlatformSummary } from "../components/platform/PlatformSummary";
import {
  type PageLink,
  type Platform,
  PLATFORM_LABELS,
  SECTION_LABELS,
  SHELL_LABELS,
  bookLink,
  releasesLink,
  scoresLink,
  statusLink,
  tracesLink,
} from "../lib/router";

export const PLATFORM_ICONS: Record<Platform, LucideIcon> = {
  generation: Sparkles,
  evaluation: ClipboardCheck,
  observability: Activity,
  delivery: Rocket,
};

/** 基盤の中の、本をまたいだページ（今あるもの） */
type FeatureAbout = "platform.generation.status" | "platform.observability.traces";

function featuresOf(platform: Platform): { label: string; about: FeatureAbout; link: PageLink; icon: LucideIcon }[] {
  switch (platform) {
    case "generation":
      return [{ label: SHELL_LABELS.status, about: "platform.generation.status", link: statusLink(), icon: Activity }];
    case "observability":
      return [
        { label: SHELL_LABELS.traces, about: "platform.observability.traces", link: tracesLink(), icon: ListTree },
      ];
    default:
      return [];
  }
}

/** 本ごとの入口：この基盤で本 1 冊を見るページ */
function bookEntry(platform: Platform, bookId: string): { label: string; link: PageLink } {
  switch (platform) {
    case "generation":
      return { label: SHELL_LABELS.overview, link: bookLink(bookId) };
    case "evaluation":
      return { label: SECTION_LABELS.scores, link: scoresLink(bookId) };
    case "observability":
      return { label: SHELL_LABELS.traces, link: tracesLink({ book: bookId }) };
    case "delivery":
      return { label: SECTION_LABELS.releases, link: releasesLink(bookId) };
  }
}

/**
 * 基盤のトップ（#511、ADR 0103）。AWS の各サービスのトップと同じく、基盤が何をするかと、
 * 本をまたいだ要約（#514、ADR 0102）・本をまたいだページ・本ごとの入口を並べる。
 */
export function PlatformPage({ platform }: { platform: Platform }) {
  const { t } = useTranslation();
  const { data: books, error } = useBooks();
  const Icon = PLATFORM_ICONS[platform];
  const features = featuresOf(platform);
  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <div>
        <h1 className="text-foreground flex items-center gap-2.5 text-[22px] font-semibold">
          <Icon size={22} className="text-primary" />
          {PLATFORM_LABELS[platform]}
        </h1>
        <p className="text-muted-foreground mt-1 text-[13px]">{t(`platform.${platform}.about`)}</p>
      </div>
      <PlatformSummary platform={platform} />
      {platform === "evaluation" && <ExperimentForm />}
      {features.length > 0 && (
        <div className="grid gap-4 md:grid-cols-2">
          {features.map((feature) => (
            <Link
              key={feature.label}
              {...feature.link}
              className="bg-card border-border hover:border-primary/40 group flex items-start gap-3 rounded-2xl border p-4"
            >
              <feature.icon size={18} className="text-primary mt-0.5 shrink-0" />
              <div className="min-w-0 flex-1">
                <div className="text-foreground flex items-center gap-1.5 text-[14px] font-semibold">
                  {feature.label}
                  <ArrowRight size={13} className="text-primary opacity-0 transition-opacity group-hover:opacity-100" />
                </div>
                <p className="text-muted-foreground mt-0.5 text-[12.5px]">{t(feature.about)}</p>
              </div>
            </Link>
          ))}
        </div>
      )}
      <section className="bg-card border-border rounded-2xl border p-4">
        <h2 className="text-foreground mb-1 text-[14px] font-semibold">{t("platform.byBook")}</h2>
        <p className="text-muted-foreground mb-3 text-[12.5px]">{t(`platform.${platform}.byBook`)}</p>
        {error && <EmptyState title={t("platform.booksUnreadable")}>{error}</EmptyState>}
        {books && books.length === 0 && <p className="text-muted-foreground text-[13px]">{t("platform.noBooks")}</p>}
        <ul className="divide-border divide-y">
          {books?.map((summary) => {
            const entry = bookEntry(platform, summary.book.id);
            return (
              <li key={summary.book.id}>
                <Link
                  {...entry.link}
                  className="hover:bg-muted flex items-center gap-3 rounded-lg px-2 py-2.5 text-[13px]"
                >
                  <BookOpen size={15} className="text-muted-foreground shrink-0" />
                  <span className="text-foreground min-w-0 flex-1 truncate">{summary.book.name}</span>
                  <span className="text-primary flex shrink-0 items-center gap-1 text-[12px]">
                    {entry.label}
                    <ArrowRight size={12} />
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      </section>
    </div>
  );
}
