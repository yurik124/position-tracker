// Типы ответов API — короткие имена для схем из OpenAPI.
// Сами схемы генерируются из бэкенда в src/types/openapi.ts командой `pnpm gen:api`
// (её же выполняют build и typecheck), поэтому расхождение фронтенда и API
// ловит проверка типов.
import type { components } from "@/types/openapi";

/** Схемы API по имени модели Pydantic. */
export type Schemas = components["schemas"];

/** Ответ GET /api/v1/health. */
export type HealthResponse = Schemas["HealthResponse"];

/** Состояние сервера или БД. */
export type HealthStatus = HealthResponse["status"];

/** Ответ GET /api/v1/version. */
export type VersionResponse = Schemas["VersionResponse"];

// --- jsonseo и настройки ---
export type BalanceOut = Schemas["BalanceOut"];
export type ApiKeyStatus = Schemas["ApiKeyStatus"];
export type ApiKeySaved = Schemas["ApiKeySaved"];
export type RegionOut = Schemas["RegionOut"];
export type RegionSearchResponse = Schemas["RegionSearchResponse"];
export type SearchEngine = Schemas["SearchEngine"];
export type Device = Schemas["Device"];

// --- Проекты и профили ---
export type ProjectIn = Schemas["ProjectIn"];
export type ProjectOut = Schemas["ProjectOut"];
export type ProfileIn = Schemas["ProfileIn"];
export type ProfileOut = Schemas["ProfileOut"];
export type BuilderRegion = Schemas["BuilderRegion"];
export type ProfileBatchIn = Schemas["ProfileBatchIn"];
export type ProfileBatchOut = Schemas["ProfileBatchOut"];
export type ProfileDefaults = Schemas["ProfileDefaults"];

// --- Модули ---
export type Feature = Schemas["Feature"];
export type FeatureScope = Schemas["FeatureScope"];
export type FeatureSource = Schemas["FeatureSource"];
export type FeatureStateOut = Schemas["FeatureStateOut"];
export type FeaturesResponse = Schemas["FeaturesResponse"];

// --- Запросы ---
export type QueryOut = Schemas["QueryOut"];
export type QueryPage = Schemas["QueryPage"];
export type QuerySort = Schemas["QuerySort"];
export type QueriesAddIn = Schemas["QueriesAddIn"];
export type QueriesAddResult = Schemas["QueriesAddResult"];
export type QueryUpdateIn = Schemas["QueryUpdateIn"];
export type BulkAction = Schemas["BulkAction"];
export type BulkActionIn = Schemas["BulkActionIn"];
export type BulkResult = Schemas["BulkResult"];
export type GroupOut = Schemas["GroupOut"];
export type TagCountOut = Schemas["TagCountOut"];
export type PriorityOut = Schemas["PriorityOut"];
export type RowIssue = Schemas["RowIssue"];

// --- Проверки ---
export type LatestPositionOut = Schemas["LatestPositionOut"];

// --- Импорт ---
export type ImportField = Schemas["ImportField"];
export type ImportPreview = Schemas["ImportPreview"];
export type ImportIn = Schemas["ImportIn"];
export type ImportResult = Schemas["ImportResult"];
export type CheckTarget = Schemas["CheckTarget"];
export type CheckEstimateOut = Schemas["CheckEstimateOut"];
export type CostRangeOut = Schemas["CostRangeOut"];
export type CheckRunOut = Schemas["CheckRunOut"];
export type CheckRunStatus = Schemas["CheckRunStatus"];

// --- Быстрая проверка ---
export type QuickCheckIn = Schemas["QuickCheckIn"];
export type QuickEstimateOut = Schemas["QuickEstimateOut"];
export type QuickCheckOut = Schemas["QuickCheckOut"];
export type QuickCheckSummary = Schemas["QuickCheckSummary"];
export type SerpCardOut = Schemas["SerpCardOut"];
export type AiAnswerOut = Schemas["AiAnswerOut"];
export type AdOut = Schemas["AdOut"];
