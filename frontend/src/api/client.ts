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

/** Одна ошибка проверки данных FastAPI (ответ 422 со списком). */
interface ValidationIssue {
  msg: string;
}

function isValidationList(detail: unknown): detail is ValidationIssue[] {
  return (
    Array.isArray(detail) &&
    detail.every(
      (item: unknown) =>
        typeof item === "object" && item !== null && "msg" in item && typeof item.msg === "string",
    )
  );
}

/** Текст ошибки из тела ответа: `{"detail": "..."}` или список ошибок проверки. */
function errorMessage(body: unknown, status: number): string {
  if (typeof body === "object" && body !== null && "detail" in body) {
    const { detail } = body;
    if (typeof detail === "string") {
      return detail;
    }
    if (isValidationList(detail)) {
      return `Неверные данные: ${detail.map((item) => item.msg).join("; ")}`;
    }
  }
  return `Ошибка сервера: ${status}`;
}

async function parseResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      // Тело не JSON — оставляем общий текст.
    }
    throw new ApiError(response.status, errorMessage(body, response.status));
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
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
  return parseResponse<T>(response);
}

/**
 * Запрос к API с телом JSON: POST, PUT или DELETE.
 *
 * @param method HTTP-метод.
 * @param path Путь без префикса.
 * @param body Тело запроса (необязательно).
 * @throws ApiError при ответе с кодом ошибки.
 */
export async function apiSend<T>(
  method: "POST" | "PUT" | "DELETE",
  path: string,
  body?: unknown,
): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    method,
    headers:
      body === undefined
        ? { Accept: "application/json" }
        : { Accept: "application/json", "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return parseResponse<T>(response);
}

/**
 * Загрузка файла (multipart/form-data).
 *
 * @param path Путь без префикса.
 * @param form Поля формы с файлом.
 * @throws ApiError при ответе с кодом ошибки.
 */
export async function apiUpload<T>(path: string, form: FormData): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    method: "POST",
    headers: { Accept: "application/json" },
    body: form,
  });
  return parseResponse<T>(response);
}

/** Текст ошибки для показа пользователю. */
export function describeError(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error) {
    return `Нет связи с сервером: ${error.message}`;
  }
  return "Неизвестная ошибка";
}
