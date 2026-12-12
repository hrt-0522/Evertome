import { useTranslation } from "react-i18next";

/** 「閉じる」の言葉（今の言語）。shadcn の部品の閉じるボタンが使う（#435） */
export function CloseText() {
  const { t } = useTranslation();
  return <>{t("common.close")}</>;
}
