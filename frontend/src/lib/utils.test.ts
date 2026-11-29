import { describe, expect, it } from "vitest";

import { cn } from "./utils";

describe("cn", () => {
  it("объединяет классы и убирает конфликтующие", () => {
    expect(cn("px-2 py-1", "px-4")).toBe("py-1 px-4");
  });

  it("пропускает ложные значения", () => {
    expect(cn("a", false, null, undefined, "b")).toBe("a b");
  });
});
