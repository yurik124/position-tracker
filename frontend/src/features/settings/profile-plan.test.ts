import { describe, expect, it } from "vitest";

import type { ProfileOut } from "@/types/api";

import { planProfiles } from "./profile-plan";

const MOSCOW = { engine: "yandex", id: 213, name: "Москва" } as const;
const RUSSIA = { engine: "yandex", id: 225, name: "Россия" } as const;
const MOSCOW_GOOGLE = { engine: "google", id: 1011969, name: "Москва" } as const;

const EXISTING: ProfileOut = {
  id: 1,
  project_id: 1,
  name: "Яндекс · ПК · Москва",
  engine: "yandex",
  device: "desktop",
  region_id: 213,
  region_name: "Москва",
  depth_pages: 10,
  break_domain: false,
  is_active: true,
  created_at: "2026-11-29T00:00:00Z",
  queries_count: 0,
};

describe("planProfiles", () => {
  it("строит все сочетания и помечает существующие, повторы и неподдерживаемые", () => {
    const plan = planProfiles(
      [MOSCOW, RUSSIA, MOSCOW_GOOGLE, MOSCOW],
      ["desktop", "tablet"],
      [EXISTING],
    );

    expect(plan.map((item) => [item.name, item.status])).toEqual([
      ["Яндекс · ПК · Москва", "exists"],
      ["Яндекс · Планшет · Москва", "new"],
      ["Яндекс · ПК · Россия", "new"],
      ["Яндекс · Планшет · Россия", "new"],
      ["Google · ПК · Москва", "new"],
      ["Google · Планшет · Москва", "unsupported"],
      ["Яндекс · ПК · Москва", "exists"],
      ["Яндекс · Планшет · Москва", "duplicate"],
    ]);
  });

  it("без регионов — пустой план", () => {
    expect(planProfiles([], ["desktop"], [])).toEqual([]);
  });
});
