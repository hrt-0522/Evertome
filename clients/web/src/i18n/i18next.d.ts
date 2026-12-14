import "i18next";
import type { ja } from "./locales/ja";

// t("…") のキーを辞書の形で確かめる（ないキーは型の検査で落ちる）
declare module "i18next" {
  interface CustomTypeOptions {
    defaultNS: "translation";
    resources: { translation: typeof ja };
  }
}
