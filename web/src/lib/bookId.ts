/**
 * 本の ID（books/ の下のフォルダ名）と公開用の名前の決まり（#207）。
 * サーバーの domain/publishing.py の SLUG_PATTERN と同じ：英小文字・数字・ハイフンで 63 文字まで。
 */
export const ENGLISH_NAME_PATTERN = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;

export const ENGLISH_NAME_RULE = "英小文字・数字・ハイフンで 63 文字までにしてください（端はハイフンにしない）。";
