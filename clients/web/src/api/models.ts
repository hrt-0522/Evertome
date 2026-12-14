import type { components, operations } from "./schema";

/**
 * API の型に、画面で使う短い名前を付ける（#352）。形はすべて api/openapi.json から作った schema.d.ts のもの。
 * ここで形を書かない（interface やオブジェクトの型を足さない。models.test.ts が確かめる）。
 * 画面が組み立てる形（一覧を続けて読んだものなど）は、組み立てる関数の戻り値から型を取る（client.ts）。
 */

export type Schemas = components["schemas"];

export type RunStatus = Schemas["RunRecord"]["status"];
export type Totals = Schemas["RunTotals"];
export type Bucket = Schemas["UsageBucket"];
export type RunRecord = Schemas["RunRecord"];
export type RunListItem = Schemas["RunListItem"];
export type RunPage = Schemas["RunPage"];
export type GraphNode = Schemas["GraphNode"];
export type GraphEdge = Schemas["GraphEdge"];
export type GraphDefinition = Schemas["GraphDefinition"];
export type RoleDescription = Schemas["RoleDescription"];
export type Frame = Schemas["Frame"];
export type Checkpoint = Schemas["Checkpoint"];
export type SpanEvent = Schemas["SpanEvent"];
export type Span = Schemas["Span"];
export type SpanPage = Schemas["SpanPage"];
export type DomainTable = Schemas["DomainTable"];
export type RunDetail = Schemas["RunDetail"];
export type Metrics = Schemas["RunMetrics"];
export type SessionLog = Schemas["SessionLog"];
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
export type LoginStatus = Schemas["AgentLoginStatus"];
export type LoginState = LoginStatus["state"];
export type PublishSettings = Schemas["PublishSettings"];
export type PublishSettingsUpdate = Schemas["PublishSettingsUpdate"];
export type PublishTarget = Schemas["PublishRequest"]["target"];
export type Deployment = Schemas["Deployment"];
export type Deployments = Schemas["Deployments"];
export type PublishConditions = Schemas["PublishConditions"];
export type PreviewConditions = Schemas["PreviewConditions"];
export type Evaluations = Schemas["Evaluations"];
export type EvaluationRun = Schemas["EvaluationRun"];
export type PublishedEvaluation = Schemas["PublishedEvaluation"];
export type VersionEntry = Schemas["VersionEntry"];
export type VersionPage = Schemas["VersionPage"];
export type BackupStatus = Schemas["BackupStatus"];
export type VersionChanges = Schemas["VersionChanges"];
export type ChapterChange = Schemas["ChapterChange"];
export type ChapterDiff = Schemas["ChapterDiff"];
export type DiffBlock = Schemas["DiffBlock"];
export type DomainDocument = Schemas["PlanDocument"];
export type PlanDocuments = Schemas["PlanDocuments"];
export type FinishState = Schemas["FinishState"];
export type FinishFinding = Schemas["FinishFinding"];
export type FinishReport = Schemas["FinishReport"];
export type FinishInfo = Schemas["FinishView"];
export type RevisionItem = Schemas["Revision"];
export type RevisionStatus = RevisionItem["status"];
export type RevisionSource = RevisionItem["source"];
/** 人が移せる修正項目の状態（採用・見送り・候補に戻す） */
export type HumanRevisionStatus = NonNullable<Schemas["RevisionUpdate"]["status"]>;
export type RevisionKind = RevisionItem["kind"];
export type RevisionPage = Schemas["RevisionPage"];
export type IntakeQuestion = Schemas["Question"];
export type IntakeEntry = Schemas["IntakeEntry"];
export type IntakeState = Schemas["IntakeState"];
export type IntakeResource = Schemas["IntakeResource"];
export type IntakeActivity = Schemas["Activity"];
export type IntakeAnswers = Schemas["IntakeTurn"]["answers"];
export type RequirementsDocument = Schemas["RequirementsDocument"];
export type RequirementsChange = Schemas["RequirementsChange"];
export type CommittedRequirements = Schemas["CommittedRequirements"];
export type ChangeDecided = Schemas["ChangeDecided"];
export type JobInfo = Schemas["JobInfo"];
export type LedgerEntry = Schemas["LedgerEntry"];
export type LedgerStatus = LedgerEntry["status"];
export type LedgerEntryPage = Schemas["LedgerEntryPage"];
export type ChatState = Schemas["ChatState"];
export type ChatEntry = ChatState["conversation"][number];
export type ChatProposal = ChatEntry["proposals"][number];
export type ChatProposalKind = ChatProposal["kind"];
export type LinkSummary = Schemas["LinkSummary"];
export type LinksState = Schemas["LinksView"];
export type BookIdChange = Schemas["BookIdChange"];
export type LinkOutcome = LinkSummary["last_outcome"];
export type EventMessage = Schemas["EventMessage"];
export type EventPage = Schemas["EventPage"];
export type EventType = EventMessage["type"];
export type SessionInfo = Schemas["SessionInfo"];
export type BookSummary = Schemas["BookSummary"];
export type ChatMessage = Schemas["ChatMessageCreate"];
/** サーバーの様子（GET /server）。code_outdated：道具を更新したあと、サーバーが古いコードのまま動いているか */
export type ServerHealth = Schemas["ServerInfo"];
/** 章（#359） */
export type ChapterItem = Schemas["ChapterItem"];
export type ChapterPage = Schemas["ChapterPage"];
export type ChapterDetail = Schemas["ChapterDetail"];
export type ChapterRound = Schemas["ChapterRound"];
export type RoundReview = Schemas["RoundReview"];
/** 章の一覧の絞り込み（GET /books/{book_id}/chapters の query。cursor と limit は client が足す） */
export type ChapterQuery = NonNullable<operations["list_chapters"]["parameters"]["query"]>;
/** 本をまたいだ状態（#379） */
export type StatusBoard = Schemas["StatusBoard"];
export type BookStatusRow = Schemas["BookStatusRow"];
export type StatusWaitItem = Schemas["Wait"];
export type StatusPlace = Schemas["Place"];
export type StatusBackup = Schemas["BackupFacts"];
export type StatusPublish = Schemas["PublishFacts"];
export type YourTurn = Schemas["YourTurnItem"];
/** 状態の絞り込み（GET /status の query） */
export type StatusQuery = NonNullable<operations["get_status"]["parameters"]["query"]>;
export type TraceItem = Schemas["TraceItem"];
export type ScorePoint = Schemas["ScorePoint"];
export type ScoreTrend = Schemas["ScoreTrend"];
export type DailyUsage = Schemas["DailyUsage"];
export type TracePage = Schemas["TracePage"];
export type TraceDetail = Schemas["TraceDetail"];
/** トレースの一覧の絞り込み（GET /books/{book_id}/traces の query。cursor と limit は client が足す） */
export type TraceQuery = NonNullable<operations["list_traces"]["parameters"]["query"]>;
