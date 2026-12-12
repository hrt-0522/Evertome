// クラスをつなぎ、Tailwind の同じ役のクラスは後のものを残す（shadcn/ui の決まりの関数）。
// 中身は npm の cn（shadcn/ui の作者たちの部品。clsx＋tailwind-merge と同じ使い方）。shadcn の CLI が出す部品も "cn" から読む（#459）
export { cn, type ClassValue } from "cn";
