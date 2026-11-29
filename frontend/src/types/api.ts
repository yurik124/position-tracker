// Типы ответов API.
// Пока написаны вручную; на этапе 3 будут генерироваться из OpenAPI
// (openapi-typescript), как требует инструкция.

export type HealthStatus = "ok" | "error";

/** Ответ GET /api/v1/health. */
export interface HealthResponse {
  status: HealthStatus;
  database: HealthStatus;
}

/** Ответ GET /api/v1/version. */
export interface VersionResponse {
  name: string;
  version: string;
}
