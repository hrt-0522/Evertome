import { BookOpen, FileDown, Package, type LucideIcon } from "lucide-react";

const OUTPUTS: { icon: LucideIcon; title: string; body: string; action: string }[] = [
  {
    icon: BookOpen,
    title: "HTML で読む",
    body: "本のサイトを、そのままブラウザで開きます。合格した章から順に入ります。",
    action: "開く",
  },
  { icon: FileDown, title: "PDF", body: "同じ HTML を印刷して、1 冊の PDF にします。", action: "ダウンロード" },
  {
    icon: Package,
    title: "公開用に書き出す",
    body: "公開に要る HTML・CSS・画像だけをまとめます（静的なサイトとして置けます）。",
    action: "書き出す",
  },
];

/** 成果物：本の HTML・PDF・公開用の書き出し。中身は実行フェーズで章が合格すると入る。 */
export function OutputsPage() {
  return (
    <div className="mx-auto max-w-4xl">
      <h1 className="text-[22px] font-semibold text-slate-50">成果物</h1>
      <p className="mt-1 text-[13px] text-slate-400">
        まだ章がありません。実行フェーズで章が検査に合格すると、ここから読めるようになります。
      </p>
      <div className="mt-5 grid gap-4 md:grid-cols-3">
        {OUTPUTS.map(({ icon: Icon, title, body, action }) => (
          <div key={title} className="glass flex flex-col rounded-2xl p-5">
            <div className="mb-3 grid h-10 w-10 place-items-center rounded-xl bg-white/5 text-slate-500">
              <Icon size={20} />
            </div>
            <div className="text-[15px] font-semibold text-slate-300">{title}</div>
            <p className="mt-1 flex-1 text-[12.5px] leading-relaxed text-slate-500">{body}</p>
            <button
              type="button"
              disabled
              className="mt-4 rounded-lg bg-white/5 px-3 py-1.5 text-[13px] text-slate-500 disabled:cursor-not-allowed"
              title="章ができてから使えます"
            >
              {action}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
