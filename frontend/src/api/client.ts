// Базовый клиент API бэкенда.

export const API_PREFIX = "/api/v1";

/** Ошибка ответа API: HTTP-код и текст для пользователя. */
export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function hasDetail(body: unknown): body is { detail: string } {
  return (
    typeof body === "object" &&
    body !== null &&
    "detail" in body &&
    typeof (body as { detail: unknown }).detail === "string"
  );
}

/**
 * GET-запрос к API.
 *
 * @param path Путь без префикса, например `/health`.
 * @param signal Сигнал отмены (передаёт TanStack Query).
 * @throws ApiError при ответе с кодом ошибки.
 */
export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    signal,
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    let message = `Ошибка сервера: ${response.status}`;
    try {
      const body: unknown = await response.json();
      if (hasDetail(body)) {
        message = body.detail;
      }
    } catch {
      // Тело не JSON — оставляем общий текст.
    }
    throw new ApiError(response.status, message);
  }
  return (await response.json()) as T;
}
