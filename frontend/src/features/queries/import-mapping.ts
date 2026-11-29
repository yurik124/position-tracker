// Сопоставление колонок файла с полями запроса.
import type { ImportField } from "@/types/api";

export const IMPORT_FIELDS: readonly ImportField[] = [
  "query",
  "group",
  "tags",
  "target_url",
  "priority",
];

export const IMPORT_FIELD_TITLES: Record<ImportField, string> = {
  query: "Запрос",
  group: "Группа",
  tags: "Теги",
  target_url: "Целевая страница",
  priority: "Приоритет",
};

/** Поле → номер колонки (с 0). */
export type ImportMapping = Partial<Record<ImportField, number>>;

/** Поле, сопоставленное с колонкой, или `undefined`. */
export function fieldOfColumn(mapping: ImportMapping, column: number): ImportField | undefined {
  return IMPORT_FIELDS.find((field) => mapping[field] === column);
}

/**
 * Назначает колонке поле (или снимает): у поля может быть только одна колонка.
 *
 * @param mapping Текущее сопоставление.
 * @param column Номер колонки.
 * @param field Поле; `undefined` — колонка не импортируется.
 */
export function assignColumn(
  mapping: ImportMapping,
  column: number,
  field: ImportField | undefined,
): ImportMapping {
  const next: ImportMapping = {};
  for (const item of IMPORT_FIELDS) {
    const value = mapping[item];
    if (value !== undefined && value !== column && item !== field) {
      next[item] = value;
    }
  }
  if (field !== undefined) {
    next[field] = column;
  }
  return next;
}

/** Названия колонок: из первой строки файла или «Колонка N». */
export function columnNames(
  rows: readonly string[][],
  width: number,
  hasHeader: boolean,
): string[] {
  return Array.from({ length: width }, (_, index) => {
    const header = hasHeader ? rows[0]?.[index]?.trim() : undefined;
    return header ? header : `Колонка ${index + 1}`;
  });
}

/** Сопоставление для API: только назначенные поля. */
export function mappingPayload(mapping: ImportMapping): Record<string, number> {
  const payload: Record<string, number> = {};
  for (const field of IMPORT_FIELDS) {
    const column = mapping[field];
    if (column !== undefined) {
      payload[field] = column;
    }
  }
  return payload;
}
