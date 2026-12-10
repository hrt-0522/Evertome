import type { components } from "./schema";
// 画面のサーバー（textbook_creator.entrypoints.api）が返す形

export type RunStatus = "running" | "waiting" | "completed" | "stopped" | "paused" | "failed";

export interface Totals {
  count: number;
  seconds: number;
  cost_usd: number;
  errors: number;
  wait_seconds?: number;
  "gen_ai.usage.input_tokens": number;
  "gen_ai.usage.output_tokens": number;
  "gen_ai.usage.cache_read.input_tokens": number;
  "gen_ai.usage.cache_creation.input_tokens": number;
}

export interface RunRecord {
  run_id: string;
  graph: string;
  graph_version: string;
  status: RunStatus;
  started_at: string;
  updated_at: string;
  ended_at: string | null;
  outcome: string | null;
  error: string | null;
  wait_until: string | null;
  wait_reason: string | null;
  resumed_at: string[];
  totals?: Totals;
}

export interface GraphNode {
  id: string;
  kind: "agent" | "function" | "subgraph" | "end";
  outcomes: string[];
  label: string;
  role: string | null;
  function: string | null;
  subgraph: string | null;
  exports: string[];
}

export interface GraphEdge {
  source: string;
  on: string;
  target: string;
  when: string | null;
  label: string;
}

export interface GraphDefinition {
  name: string;
  version: string;
  entry: string;
  label: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface RoleDescription {
  name: string;
  description: string;
  allowed_tools: string[];
  skills: string[];
  required_skills: string[];
  protected_paths: string | null;
  output_schema: string | null;
  output_handler: string | null;
  prompt: string | null;
  model: string | null;
  max_turns: number | null;
  max_budget_usd: number | null;
  setting_sources: string[];
  permission_mode: string;
}

export interface Frame {
  graph: string;
  node: string;
  context: Record<string, unknown>;
}

export interface Checkpoint {
  frames: Frame[];
  step: number;
  edge_counts: Record<string, number>;
  current: { graph: string; node: string; span_id: string; started_at: string } | null;
}

export interface SpanEvent {
  name: string;
  time: string;
  attributes: Record<string, unknown>;
}

export interface Span {
  trace_id: string;
  span_id: string;
  parent_span_id: string | null;
  name: string;
  start_time: string;
  end_time: string | null;
  status: "ok" | "error" | "interrupted" | "denied" | null;
  attributes: Record<string, unknown>;
  events: SpanEvent[];
}

export interface DomainTable {
  title?: string;
  columns: string[];
  rows: unknown[][];
}

export interface RunDetail {
  run: RunRecord;
  graph: {
    entry: string;
    graphs: Record<string, GraphDefinition>;
    roles: Record<string, RoleDescription>;
  } | null;
  checkpoint: Checkpoint | null;
  live: { open_spans: Span[] } | null;
  domain: DomainTable | null;
}

export interface Bucket extends Totals {}

export interface Metrics {
  totals: Totals;
  by_role: Record<string, Bucket>;
  by_node: Record<string, Bucket>;
  by_context: Record<string, Record<string, Bucket>>;
  tools: Record<string, Bucket>;
  waits: Record<string, number>;
  outcomes: Record<string, Record<string, number>>;
  skills: Record<string, { configured: string[]; loaded: string[]; used: string[] }>;
  edges: Record<string, number>;
}

// ---- 画面のサーバー（本、Start/Stop、要件定義） ----

export type Desired = "running" | "stopped" | "idle";

export interface Book {
  id: string;
  name: string;
  root: string;
  simulate: boolean;
  created_at: string;
  publish_slug: string; // 公開用の名前（公開したサイトの URL のフォルダ名。#74）
}

/** 公開の設定（3 冊で共通。#74）。repo_url は公開用リポジトリ、site_url は Cloudflare Pages の本番の URL。 */
/** アプリのログイン（エージェントが使う長期トークン）。トークンの値そのものは返らない。 */
export type LoginState = "missing" | "ok" | "renew_soon" | "failed";

export interface LoginStatus {
  state: LoginState;
  configured: boolean;
  saved_at: string | null;
  expires_hint: string | null;
  failed_at: string | null;
  failure_message: string | null;
  checked_at: string | null;
  check_ok: boolean | null;
  check_message: string | null;
}

export interface PublishSettings {
  repo_url: string;
  site_url: string;
}

export type PublishTarget = "preview" | "production";

export interface PublishResult {
  target: PublishTarget;
  target_label: string;
  branch: string;
  changed: boolean; // false なら、前と同じ中身で何もしていない
  commit: string | null;
  url: string | null; // サイトの URL の設定がなければ null
}

/** 本のバージョンの記録の 1 件（本のフォルダの git の 1 コミット。#86） */
export interface VersionEntry {
  commit: string;
  short: string;
  recorded_at: string;
  message: string;
  files_changed: number;
}

/** 控え（本ごとの非公開の GitHub リポジトリ）の状態。remote_url が空なら控えを送らない */
export interface BackupStatus {
  remote_url: string;
  pushed_commit: string | null;
  last_push_at: string | null;
  last_error: string | null;
  unpushed: number; // まだ送っていない記録の数
}

export interface VersionHistory {
  entries: VersionEntry[]; // 新しい順、50 件まで
  backup: BackupStatus;
}

export interface DomainDocument {
  id: string;
  title: string;
  markdown: string;
  updated_at: string | null;
}

export interface BookStatus {
  desired: Desired;
  alive: boolean;
  pid: number | null;
  latest_run:
    | (Pick<
        RunRecord,
        "run_id" | "graph" | "status" | "started_at" | "updated_at" | "wait_until" | "wait_reason" | "outcome" | "error"
      > & { graph_label?: string; outcome_label?: string })
    | null;
  graph: string; // 見ているグラフ（最後に Start したもの）
  graph_label: string;
  next_graph: string; // 次に Start したら始まるグラフ
  next_graph_label: string;
  design_version: string | null; // 確定したいちばん新しい設計書のバージョン
  code_outdated: boolean; // 動いているループが、更新前の古いコードで動いているか
  restarting: boolean; // 新しいコードで続きから動かすため、止めている途中
  message: string;
}

export type ChapterStatus = "todo" | "passed" | "needs_human";

export interface ChapterProgress {
  id: string;
  title: string;
  part_id: string;
  status: ChapterStatus;
  status_label: string;
  attempts: number;
  note: string;
  waiting_for: string[]; // まだ置かれていない素材の ID（あるあいだは書かずに後回し）
  page: boolean; // 書き出したページがあるか
}

/** 実行フェーズの進み具合（実行をまだ始めていなければ null）。 */
export interface Writing {
  design_version: string;
  counts: Record<ChapterStatus, number>;
  waiting: number; // 素材待ちの章（これからに含まれる）
  chapters: ChapterProgress[];
  // 表紙の本文（#80）。written は原稿（manuscript/index/draft.html）があるか
  cover: { status: ChapterStatus; status_label: string; attempts: number; note: string; written: boolean };
  site: boolean;
  conflicts: boolean;
}

export interface BookSummary {
  book: Book;
  intake: { title: string; schema: JsonSchema };
  status?: BookStatus;
  writing: Writing | null;
  assets: AssetTask[];
  // 修正項目（まだなければ null）。yours はあなたの判断待ち、unjudged は振り分け役がまだ見ていない候補
  revisions: { counts: Record<RevisionStatus, number>; yours: number; unjudged: number } | null;
  finish: { state: FinishState; report: FinishReport | null } | null; // 仕上げ（まだなければ null）
  // 本ごとの切り替え。verify_code：章のコードを検証役がサンドボックスで動かして確かめる（#68）
  // verify_domains：検証役が取りに行ってよいデータの置き場（#91）
  settings?: { verify_code: boolean; verify_domains?: string[] };
  error?: string;
}

/** 新しい本（#100）。控えのリポジトリを作れなかったら、その理由。 */
export interface NewBookSummary extends BookSummary {
  backup_error: string | null;
}

/** 仕上げの状態。completed：仕上げのグラフが終わった（ここから修正のフェーズ）。
 *  awaiting_human は前の作り（人が完成にしていたころ）の名残で、仕上げ済みとして扱う。 */
export interface FinishState {
  status?: "awaiting_human" | "completed";
  completed_at?: string;
  note?: string;
}

export interface FinishFinding {
  kind: "表記" | "用語" | "言い回し" | "図" | "食い違い";
  pages: string[];
  location: string;
  problem: string;
  fix: string;
  review?: string;
}

export interface FinishReport {
  created_at: string;
  reviews: { name: string; title: string; summary: string; findings: FinishFinding[]; limitations?: string }[];
  automatic: FinishFinding[];
  finisher: { summary?: string; results?: { finding: number; done: boolean; note: string }[] };
  human: FinishFinding[];
  human_items: string[];
  ledger: { candidates?: number; added?: number; conflicts?: number }; // added は台帳に直接足していた頃の報告
  checks: { summary?: string; problems?: string[] };
  needs_human_chapters: { id: string; title: string; note: string }[];
  assumptions: string[];
  ledger_conflicts: string;
  limitations: string[];
}

export interface FinishInfo {
  state: FinishState;
  report: FinishReport | null;
  diff: string;
}

/** 修正項目の状態。候補・採用・見送りは人が、直し中・直した・要確認は直すループが付ける。 */
export type RevisionStatus = "candidate" | "accepted" | "fixing" | "fixed" | "needs_human" | "declined";
export type RevisionSource = "human" | "chat" | "feedback" | "check" | "finish";

export type RevisionKind = "fix" | "rewrite";

export interface RevisionItem {
  id: string;
  source: RevisionSource;
  source_label: string;
  status: RevisionStatus;
  status_label: string;
  kind: RevisionKind; // fix：直す。rewrite：章を 1 つ、執筆役が書き直す
  pages: string[];
  location: string;
  problem: string;
  request: string;
  quoted: boolean; // problem が読者の書いた文そのままか
  created_at: string;
  updated_at: string;
  history: { time: string; event: string; note: string }[];
  editable: boolean;
  next_statuses: RevisionStatus[]; // 人が移せる状態
  judged: boolean; // 振り分け役が見たか（読者と仕上げから届いた候補だけが使う）
  ask: string; // 2026-11-18 より前の振り分け役が、あなたに決めてほしいとしたこと（今は書かない。次の振り分けで消える）
}

export interface RevisionsState {
  items: RevisionItem[];
  counts: Record<RevisionStatus, number>;
  pages: { id: string; label: string }[]; // 選べるページ（表紙・章・付録）
  auto_revise: boolean; // 採用した項目を、見回りが自動で直すか
}

/** 設計書が求める、人が入手して置く素材（画面の「あなたがやること」）。 */
export interface AssetTask {
  id: string;
  title: string;
  purpose: string;
  source: string;
  steps: string[];
  files: string; // 置いたかを確かめるファイルの形（glob）
  chapters: string[];
  folder: string; // 置く場所
  placed: boolean;
  placed_files: number;
}

export interface JsonSchema {
  type?: string;
  title?: string;
  enum?: string[];
  items?: JsonSchema;
  properties?: Record<string, JsonSchema>;
  required?: string[];
  description?: string;
}

export interface IntakeQuestion {
  id: string;
  text: string;
  kind: "single" | "multiple" | "text";
  options: string[];
  allow_other: boolean;
}

export interface IntakeEntry {
  role: "agent" | "user" | "system";
  time: string;
  text?: string;
  questions?: IntakeQuestion[];
  answers?: Record<string, unknown>;
  draft_patch?: Record<string, unknown>;
  ready?: boolean;
  version?: number;
  edited?: boolean;
}

export interface IntakeState {
  conversation: IntakeEntry[];
  draft: Record<string, unknown>;
  problems: string[];
  can_commit: boolean;
  versions: { number: number; path: string; committed_at: string }[];
  pending_questions: IntakeQuestion[];
  busy: boolean;
  error: string | null;
  activity: IntakeActivity | null;
  committed: Record<string, unknown> | null;
  change?: RequirementsChange | null; // 設計書より新しい要件書のバージョンの、影響の見積もり（#62）
  resources: IntakeResource[]; // 人が置いた資料（requirements/resources/。#71）
}

/** 要件定義の資料（人が置いたファイル）と、エージェントが読めるか（#71） */
export interface IntakeResource {
  name: string;
  size: number;
  kind: "pdf" | "text" | "image" | "other";
  kind_label: string;
  readable: boolean;
  read_path: string | null;
  pages: number | null;
  empty_pages: number;
  note: string;
  summary: string;
}

/** 要件書の変更の影響の見積もり（requirements/changes/vNNN.json）。人が「一部を直す」か「計画からやり直す」かを選ぶ */
export interface RequirementsChange {
  version: number;
  previous: number;
  status: "assessing" | "assessed" | "failed" | "applying" | "apply_failed" | "applied";
  decision: "" | "partial" | "whole";
  error?: string;
  scope?: "partial" | "whole";
  reason?: string;
  rewrite?: { chapter_id: string; reason: string }[];
  new_chapters?: { title: string; part_id: string; after: string; scope: string; reason: string }[];
  other?: string[];
}

export interface IntakeActivity {
  started_at: string | null;
  steps: { time: string; who: string; what: string }[];
  count: number;
}

// 決めごと台帳（全フェーズで 1 つ）。decided だけを機械の検査と役が守る。
export type LedgerStatus = "decided" | "candidate" | "rejected";
export interface LedgerEntry {
  id: string;
  kind: string;
  subject: string;
  value: string;
  avoid: string[];
  basis: string;
  decided_in: string;
  status: LedgerStatus;
  note: string; // 自動の振り分けのメモ（人に聞く理由、却下の理由）
  conflicts?: { id: string; subject: string; value: string; reason: string }[]; // 候補と矛盾する決定
}
export interface LedgerState {
  entries: LedgerEntry[];
  counts: Record<LedgerStatus, number>;
}
/** 決定の値を差し替えた結果（#58）。本文をそろえる修正項目（採用）を足した数を付ける */
export interface LedgerReplaceResult extends LedgerState {
  revisions_added: number;
}
export interface LedgerBulkResult extends LedgerState {
  revisions_added: number; // 承認した決めごとに合わせて本文を直す修正項目（採用済み）
  approved?: number; // まとめて承認
  held?: number; // まとめて承認で、決定と矛盾して残した候補
  summary?: string; // 振り分け直す
}

// 右のチャット欄。「修正」のページでは、修正項目の案（proposals）を返す。
/** チャットの案の種類（#56）。fix・rewrite は新しい修正項目、retry・decline は今ある修正項目への案 */
export type ChatProposalKind = "fix" | "rewrite" | "retry" | "decline";

export interface ChatProposal {
  id: string;
  kind?: ChatProposalKind; // 2026-11-18 より前の案にはない（fix）
  item_id?: string; // retry・decline のとき：対象の修正項目
  pages: string[];
  location: string;
  problem: string;
  request: string;
}

export interface ChatEntry {
  role: "agent" | "user" | "system";
  time: string;
  text?: string;
  page?: string;
  questions?: IntakeQuestion[];
  answers?: Record<string, unknown>;
  proposals?: ChatProposal[];
  proposal?: string;
  item?: string;
}

export interface ChatState {
  conversation: ChatEntry[];
  accepted: Record<string, string>; // 案の ID → 修正項目の ID
  pending_questions: IntakeQuestion[];
  busy: boolean;
  error: string | null;
  activity: IntakeActivity | null;
}

/** 見に行ったリンク（#168）。型は api/openapi.json から作ったもの（手で書かない） */
export type LinkSummary = components["schemas"]["LinkSummary"];
export type LinksState = components["schemas"]["LinksView"];
export type BookIdChange = components["schemas"]["BookIdChange"];
export type LinkOutcome = LinkSummary["last_outcome"];
