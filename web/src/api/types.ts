import type { components } from "./schema";
// 画面のサーバー（textbook_creator.entrypoints.api）が返す形

// ---- 実行（runs/）。型は api/openapi.json から作ったもの（手で書かない。#146） ----

type RunSchemas = components["schemas"];
export type RunStatus = RunSchemas["RunRecord"]["status"];
export type Totals = RunSchemas["RunTotals"];
export type Bucket = RunSchemas["UsageBucket"];
export type RunRecord = RunSchemas["RunRecord"];
export type RunListItem = RunSchemas["RunListItem"];
export type RunPage = RunSchemas["RunPage"];
export type GraphNode = RunSchemas["GraphNode"];
export type GraphEdge = RunSchemas["GraphEdge"];
export type GraphDefinition = RunSchemas["GraphDefinition"];
export type RoleDescription = RunSchemas["RoleDescription"];
export type Frame = RunSchemas["Frame"];
export type Checkpoint = RunSchemas["Checkpoint"];
export type SpanEvent = RunSchemas["SpanEvent"];
export type Span = RunSchemas["Span"];
export type SpanPage = RunSchemas["SpanPage"];
export type DomainTable = RunSchemas["DomainTable"];
export type RunDetail = RunSchemas["RunDetail"];
export type Metrics = RunSchemas["RunMetrics"];
export type SessionLog = RunSchemas["SessionLog"];

// ---- 画面のサーバー（本、Start/Stop、要件定義） ----

// 本・本の設定・進行の型は api/openapi.json から作ったもの（手で書かない。#144）
type Schemas = components["schemas"];
export type Desired = Schemas["LoopStatus"]["desired"];
export type Book = Schemas["BookInfo"];
export type BookStatus = Schemas["LoopStatus"];
export type BookSettings = Schemas["BookSettings"];
export type BookSettingsUpdate = Schemas["BookSettingsUpdate"];
export type ChapterStatus = Schemas["ChapterSummary"]["status"];
export type ChapterProgress = Schemas["ChapterSummary"];
export type Writing = Schemas["WritingProgress"];
export type AssetTask = Schemas["AssetTask"];
export type BookPage = Schemas["BookPage"];
export type BookTrashed = Schemas["BookTrashed"];
/** 本 1 冊のまとめ。intake.schema は JSON Schema の文書（API では自由な形）なので、画面はその形として読む */
export type BookSummary = Omit<Schemas["BookSummary"], "intake"> & { intake: { title: string; schema: JsonSchema } };
export type NewBookSummary = BookSummary & { backup_error: string | null };

// アプリのログイン・公開・バージョンの記録と控えの型も、api/openapi.json から作ったもの（#148）
/** アプリのログイン（エージェントが使う長期トークン）。トークンの値そのものは返らない。 */
export type LoginStatus = Schemas["AgentLoginStatus"];
export type LoginState = LoginStatus["state"];
/** 公開の設定（全部の本で共通。#74）。repo_url は公開用リポジトリ、site_url は Cloudflare Pages の本番の URL。 */
export type PublishSettings = Schemas["PublishSettings"];
export type PublishSettingsUpdate = Schemas["PublishSettingsUpdate"];
export type PublishTarget = Schemas["PublishRequest"]["target"];
export type PublishResult = Schemas["PublishResult"];
export type Deployment = Schemas["Deployment"];
export type Deployments = Schemas["Deployments"];
export type PublishConditions = Schemas["PublishConditions"];
export type PreviewConditions = Schemas["PreviewConditions"];
export type Evaluations = Schemas["Evaluations"];
export type EvaluationRun = Schemas["EvaluationRun"];
export type PublishedEvaluation = Schemas["PublishedEvaluation"];
/** 本のバージョンの記録の 1 件（本のフォルダの git の 1 コミット。#86） */
export type VersionEntry = Schemas["VersionEntry"];
export type VersionPage = Schemas["VersionPage"];
/** 控え（本ごとの非公開の GitHub リポジトリ）の状態。remote_url が空なら控えを送らない */
export type BackupStatus = Schemas["BackupStatus"];

// ---- 計画の文書と仕上げ（#146） ----

export type DomainDocument = RunSchemas["PlanDocument"];
export type PlanDocuments = RunSchemas["PlanDocuments"];
/** 仕上げの状態。completed：仕上げのグラフが終わった（ここから修正のフェーズ）。
 *  awaiting_human は前の作り（人が完成にしていたころ）の名残で、仕上げ済みとして扱う。 */
export type FinishState = RunSchemas["FinishState"];
export type FinishFinding = RunSchemas["FinishFinding"];
export type FinishReport = RunSchemas["FinishReport"];
export type FinishInfo = RunSchemas["FinishView"];

/** 修正項目の状態。候補・採用・見送りは人が、直し中・直した・要確認は直すループが付ける。
 *  型は api/openapi.json から作ったもの（手で書かない。#147） */
export type RevisionItem = components["schemas"]["Revision"];
export type RevisionStatus = RevisionItem["status"];
export type RevisionSource = RevisionItem["source"];
export type RevisionKind = RevisionItem["kind"];
export type RevisionPage = components["schemas"]["RevisionPage"];

/** 修正の画面の形（画面が組み立てる）：全部の修正項目（一覧を続けて読んだもの）、数、選べるページ、
 *  採用した項目を見回りが自動で直すか（本の設定の auto_revise） */
export interface RevisionsState {
  items: RevisionItem[];
  counts: RevisionPage["counts"];
  pages: RevisionPage["pages"];
  auto_revise: boolean;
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

/** 要件定義（#145）。型は api/openapi.json から作ったもの（手で書かない） */
export type IntakeQuestion = components["schemas"]["Question"];
export type IntakeEntry = components["schemas"]["IntakeEntry"];
export type IntakeState = components["schemas"]["IntakeState"];
export type IntakeResource = components["schemas"]["IntakeResource"];
export type IntakeActivity = components["schemas"]["Activity"];
export type IntakeAnswers = components["schemas"]["IntakeTurn"]["answers"];
export type RequirementsDocument = components["schemas"]["RequirementsDocument"];
export type RequirementsChange = components["schemas"]["RequirementsChange"];
export type CommittedRequirements = components["schemas"]["CommittedRequirements"];
export type ChangeDecided = components["schemas"]["ChangeDecided"];
/** 仕事（長い処理。#149） */
export type JobInfo = components["schemas"]["JobInfo"];

// 決めごと台帳（全フェーズで 1 つ）。decided だけを機械の検査と役が守る。型は api/openapi.json から作ったもの（#147）
export type LedgerEntry = components["schemas"]["LedgerEntry"];
export type LedgerStatus = LedgerEntry["status"];
export type LedgerEntryPage = components["schemas"]["LedgerEntryPage"];
/** 台帳の画面の形（画面が組み立てる）：全部の決めごと（一覧を続けて読んだもの）と数 */
export interface LedgerState {
  entries: LedgerEntry[];
  counts: LedgerEntryPage["counts"];
}
/** 決定の値を差し替えた結果（#58）。本文をそろえる修正項目（採用）を足した数を付ける */
export type LedgerReplaceResult = LedgerState & { revisions_added: number };
export type LedgerBulkResult = LedgerState & {
  revisions_added: number; // 承認した決めごとに合わせて本文を直す修正項目（採用済み）
  approved?: number; // まとめて承認
  held?: number; // まとめて承認で、決定と矛盾して残した候補
  summary?: string; // 振り分け直す
};

// 右のチャット欄。「修正」のページでは、修正項目の案（proposals）を返す。型は api/openapi.json から作ったもの（#147）
export type ChatState = components["schemas"]["ChatState"];
export type ChatEntry = ChatState["conversation"][number];
export type ChatProposal = ChatEntry["proposals"][number];
/** チャットの案の種類（#56）。fix・rewrite は新しい修正項目、retry・decline は今ある修正項目への案 */
export type ChatProposalKind = ChatProposal["kind"];

/** 見に行ったリンク（#168）。型は api/openapi.json から作ったもの（手で書かない） */
export type LinkSummary = components["schemas"]["LinkSummary"];
export type LinksState = components["schemas"]["LinksView"];
export type BookIdChange = components["schemas"]["BookIdChange"];
export type LinkOutcome = LinkSummary["last_outcome"];

/** 変化のイベント（#150）。型は api/openapi.json から作ったもの（手で書かない） */
export type EventMessage = components["schemas"]["EventMessage"];
export type EventPage = components["schemas"]["EventPage"];
export type EventType = EventMessage["type"];

/** 画面のログインの中身（#151）。型は api/openapi.json から作ったもの（手で書かない） */
export type SessionInfo = components["schemas"]["SessionInfo"];
