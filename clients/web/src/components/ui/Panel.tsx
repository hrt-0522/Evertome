import { useId } from "react";
import type { ReactNode } from "react";

interface PanelProps {
  title?: ReactNode;
  actions?: ReactNode;
  className?: string;
  bodyClassName?: string;
  children: ReactNode;
}

export function Panel({ title, actions, className = "", bodyClassName = "p-4", children }: PanelProps) {
  // 見出しがあれば、その名前の区切り（region）として読み上げと画面テストで見つけられるようにする
  const titleId = useId();
  return (
    <section className={`glass rounded-2xl ${className}`} aria-labelledby={title ? titleId : undefined}>
      {(title || actions) && (
        <header className="border-border flex items-center justify-between gap-3 border-b px-4 py-3">
          <h2 id={titleId} className="text-foreground min-w-0 text-[13px] font-semibold tracking-wide">
            {title}
          </h2>
          <div className="flex items-center gap-2">{actions}</div>
        </header>
      )}
      <div className={bodyClassName}>{children}</div>
    </section>
  );
}
