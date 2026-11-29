import { describe, expect, it } from "vitest";

import { assignColumn, columnNames, fieldOfColumn, mappingPayload } from "./import-mapping";

describe("сопоставление колонок импорта", () => {
  it("назначает поле колонке и снимает его с прежней колонки", () => {
    const mapping = assignColumn({ query: 0, group: 1 }, 2, "group");

    expect(mapping).toEqual({ query: 0, group: 2 });
    expect(fieldOfColumn(mapping, 1)).toBeUndefined();
    expect(fieldOfColumn(mapping, 2)).toBe("group");
  });

  it("новое поле заменяет прежнее поле колонки", () => {
    expect(assignColumn({ query: 0, tags: 1 }, 1, "priority")).toEqual({ query: 0, priority: 1 });
  });

  it("колонку можно не импортировать", () => {
    expect(assignColumn({ query: 0, tags: 1 }, 1, undefined)).toEqual({ query: 0 });
  });

  it("берёт названия из заголовков или нумерует колонки", () => {
    const rows = [
      ["Запрос", " "],
      ["a", "b"],
    ];

    expect(columnNames(rows, 3, true)).toEqual(["Запрос", "Колонка 2", "Колонка 3"]);
    expect(columnNames(rows, 2, false)).toEqual(["Колонка 1", "Колонка 2"]);
  });

  it("отдаёт в API только назначенные поля", () => {
    expect(mappingPayload({ query: 0, group: undefined, tags: 2 })).toEqual({ query: 0, tags: 2 });
  });
});
