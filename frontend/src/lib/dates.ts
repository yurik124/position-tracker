// Даты для показа: в API — UTC, в интерфейсе — московское время (раздел 3.2 инструкции).

const dateTimeFormatter = new Intl.DateTimeFormat("ru-RU", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "Europe/Moscow",
});

/** «30.11.2026, 14:05» по Москве. */
export function formatDateTime(value: string): string {
  return dateTimeFormatter.format(new Date(value));
}
