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
