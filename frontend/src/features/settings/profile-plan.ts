// Предпросмотр конструктора профилей: какие профили получатся из регионов и устройств.
// Те же правила, что на сервере, — чтобы показать результат до нажатия «Создать».
import { ENGINE_DEVICES, profileTitle } from "@/lib/labels";
import type { BuilderRegion, Device, ProfileOut } from "@/types/api";

export type PlannedStatus = "new" | "exists" | "duplicate" | "unsupported";

export interface PlannedProfile {
  name: string;
  status: PlannedStatus;
}

export const PLANNED_STATUS_TITLES: Record<PlannedStatus, string> = {
  new: "будет создан",
  exists: "уже есть",
  duplicate: "повторяется",
  unsupported: "не поддерживается",
};

/**
 * Профили для всех сочетаний «регион × устройство».
 *
 * @param regions Выбранные регионы (каждый со своей ПС).
 * @param devices Выбранные устройства.
 * @param existing Профили, уже созданные в проекте.
 */
export function planProfiles(
  regions: readonly BuilderRegion[],
  devices: readonly Device[],
  existing: readonly ProfileOut[],
): PlannedProfile[] {
  const taken = new Set(existing.map((p) => `${p.engine}|${p.device}|${p.region_id}`));
  const planned = new Set<string>();
  const result: PlannedProfile[] = [];
  for (const region of regions) {
    for (const device of new Set(devices)) {
      const key = `${region.engine}|${device}|${region.id}`;
      const name = profileTitle(region.engine, device, region.name);
      let status: PlannedStatus = "new";
      if (!ENGINE_DEVICES[region.engine].includes(device)) {
        status = "unsupported";
      } else if (taken.has(key)) {
        status = "exists";
      } else if (planned.has(key)) {
        status = "duplicate";
      } else {
        planned.add(key);
      }
      result.push({ name, status });
    }
  }
  return result;
}
