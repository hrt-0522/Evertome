import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

/** クラスをつなぎ、Tailwind の同じ役のクラスは後のものを残す（shadcn/ui の決まりの関数。#369） */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
