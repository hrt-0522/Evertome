import { useTranslation } from "react-i18next";
import { Link } from "@tanstack/react-router";
import { ArrowRight, UserRound } from "lucide-react";
import type { YourTurnItem } from "../../lib/bookOverview";

/**
 * あなたの番（#358、docs/design/ui.md 5 節）：人の答えを待っているものを、本の概要のいちばん上に出す。
 * 知らせの仕組み（メール・通知）は作らない（2026-12-07 の決定）ので、ここを見れば分かるようにする。
 */
export function YourTurnPanel({ items }: { items: YourTurnItem[] }) {
  const { t } = useTranslation();
  const waiting = items.length > 0;
  return (
    <section
      aria-label={t("yourTurn.title")}
      className={`glass rounded-2xl p-4 ${waiting ? "ring-1 ring-amber-400/40" : ""}`}
    >
      <div className="flex items-center gap-2">
        <UserRound aria-hidden="true" size={16} className={waiting ? "text-amber-300" : "text-muted-foreground"} />
        <h2 className="text-[15px] font-semibold text-slate-100">{t("yourTurn.title")}</h2>
        {waiting && <span className="text-[12px] text-amber-200">{t("yourTurn.count", { count: items.length })}</span>}
      </div>
      {waiting ? (
        <ul className="mt-2 divide-y divide-white/5">
          {items.map((item) => {
            const body = (
              <>
                <span className="flex-1">{item.title}</span>
                {item.count !== null && (
                  <span className="text-[12px] text-amber-200">{t("yourTurn.items", { count: item.count })}</span>
                )}
                <ArrowRight aria-hidden="true" size={13} className="text-muted-foreground" />
              </>
            );
            const style = "flex items-center gap-2 py-2 text-[13px] text-slate-100 hover:text-cyan-200";
            return (
              <li key={item.id} data-your-turn={item.id}>
                {item.link ? (
                  <Link {...item.link} className={style}>
                    {body}
                  </Link>
                ) : (
                  <a href={`#${item.anchor}`} className={style}>
                    {body}
                  </a>
                )}
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="text-muted-foreground mt-1 text-[12.5px]">{t("yourTurn.none")}</p>
      )}
    </section>
  );
}
