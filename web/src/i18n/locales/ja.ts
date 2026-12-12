/**
 * 日本語の辞書（正本）。英語の辞書（en.ts）は、これと同じ形でなければ型の検査で落ちる（#429、ADR 0074）。
 * 場所の名前（左の案内・タブ・パンくず・ページの題）は lib/router.ts の英語の定数で、ここには入れない（ADR 0065）。
 * {{name}} は差し込む値。
 */
export const ja = {
  common: {
    loading: "読み込み中…",
    close: "閉じる",
    resizeHint: "ドラッグで幅を変える（ダブルクリックで元に戻す）",
  },
  shell: {
    tagline: "本をつくるループ",
    navigation: "案内",
    breadcrumbs: "パンくず",
    resizeNav: "メニューの幅を変える",
    expandNav: "メニューを広げる",
    collapseNav: "メニューをたたむ",
    openMenu: "メニューを開く",
    openChat: "チャットを開く（使い方を聞く・修正を頼む）",
    yourTurn: "（あなたの番 {{count}} つ）",
    signOutHint: "ログアウト（ID 提供元のログインも終える）",
  },
  routes: {
    bookUnreadable: "本を読めませんでした",
    runUnreadable: "実行を読めませんでした",
    traceUnreadable: "トレースを読めませんでした",
    unknownBook: "本が分かりません",
    unknownBookHint: "トレースの一覧から、本を選んで開き直してください。",
    notFound: "このページはありません",
    notFoundHint: "左の「Books」から開き直してください。",
  },
  serverNotice: {
    outdated:
      "画面のサーバーが、道具を更新する前の古いコードで動いています。ターミナルで次のコマンドを実行して、サーバーを起こし直してください。そのあと、このページを読み込み直します。",
  },
  run: {
    started: "開始 {{time}}",
    resumed: "再開 {{count}} 回",
    quotaWait: "利用枠の上限で待っています：{{time}} まで",
    paused: "一時停止：{{reason}}",
    pausedHint: "で続きから",
    tabs: "実行の中のタブ",
    live: "ライブ接続中",
    offline: "接続していない",
  },
  chat: {
    resize: "チャット欄の幅を変える",
    roleRevise: "使い方の説明と、修正の聞き取り",
    roleDefault: "使い方の説明",
    noBook: "本を開くと使えます。会話は本ごとに残ります。",
    intro: "Textbook Creator の使い方や、この本の状態を聞けます。",
    introRevise:
      " 直したいところを書くと、修正項目の案にします。要確認の項目は、やり直す・章を書き直す・見送るの案にします。案はボタンを押すまで何も変えません。",
    introDefault: " 本を直したいときは、「Revisions」のページで話しかけてください。",
    thinking: "考えています…",
    send: "送る",
    placeholderRevise: "直したいところや、聞きたいこと（⌘ + Enter で送る）",
    placeholderDefault: "聞きたいこと（⌘ + Enter で送る）",
    location: "場所：",
    reason: "理由：",
    request: "直し方：",
    appliedToItem: "{{itemId}} に反映しました",
    madeItem: "修正項目 {{itemId}} にしました",
    listSeparator: "、",
    proposalHeading: "{{title}}（{{targets}}）",
    proposal: {
      fix: { title: "修正項目の案", button: "修正項目にする" },
      rewrite: { title: "章を書き直す案", button: "章の書き直しにする" },
      retry: { title: "やり直す案", button: "やり直す" },
      decline: { title: "見送る案", button: "見送る" },
    },
  },
  login: {
    section: "アプリのログイン",
    headline: "アプリのログイン：",
    state: {
      missing: "まだ入れていません。入れるまで、エージェントは動けません",
      ok: "入れてあります",
      renew_soon: "もうすぐ切れる目安です。早めに入れ直してください",
      failed: "使えませんでした。トークンを入れ直してください",
    },
    about: "エージェントは、ターミナルの claude とは別の、このアプリ専用のログインで動きます。",
    savedAndExpires: "保存 {{saved}}・切れる目安 {{expires}}",
    checked: "確かめた結果（{{time}}）：{{message}}",
    verifyHint: "軽いモデルに短い問い合わせを 1 回して確かめます（利用枠を少し使います）",
    verifying: "確かめています…",
    verify: "確かめる",
    replace: "入れ直す",
    stepRunBefore: "ターミナルで",
    stepRunAfter: "を実行し、ブラウザで許可します（ターミナルの claude のログインは変わりません）。",
    stepPasteBefore: "表示されたトークン（",
    stepPasteAfter: "で始まる 1 行）を下に貼って保存します。1 年ほど使えます。",
    token: "トークン",
    tokenLabel: "長期トークン",
    saving: "保存しています…",
    save: "保存",
    cancel: "やめる",
    remove: "消す",
    neverStops: "ループはログイン待ちのあいだも止まりません。入れ直すと、10 分以内に続きから動きます。",
  },
  session: {
    section: "画面のログイン",
    required: "ログインが要ります",
    failed: "ログインできませんでした：{{error}}",
    noProvider: "この Mac の外から開いています。ID 提供元がまだ設定されていないので、Mac の上で開いてください。",
    withProvider: "この Mac の外から開いています。ID 提供元（Google のアカウント）でログインします。",
    signIn: "ログイン",
  },
  settings: {
    about: "全部の本で共通の設定です。本ごとの設定は、本の中の「Settings」にあります。",
    language: {
      section: "表示する言語",
      about: "画面の言葉の言語です。このブラウザに覚えます。本の中身とエージェントの答えの言語は変わりません。",
      untranslated: "英語にまだ訳していないページは、日本語で出ます。",
    },
    server: {
      section: "サーバーの状態",
      apiVersion: "API のバージョン",
      booksDir: "本を置くフォルダ",
      startedAt: "起こした時刻",
      code: "コード",
      outdated: "更新前の古いコードで動いています（上の案内で起こし直します）",
      latest: "最新",
    },
  },
};

/** 辞書の形（値はどの言語でも文字列） */
export type Messages = DeepStrings<typeof ja>;

type DeepStrings<T> = { [K in keyof T]: T[K] extends string ? string : DeepStrings<T[K]> };
