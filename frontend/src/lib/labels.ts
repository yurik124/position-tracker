// Названия значений API для интерфейса.
import type { Device, FeatureScope, FeatureSource, SearchEngine } from "@/types/api";

export const ENGINES: readonly SearchEngine[] = ["yandex", "google"];
export const DEVICES: readonly Device[] = ["desktop", "mobile", "tablet"];

export const ENGINE_TITLES: Record<SearchEngine, string> = {
  yandex: "Яндекс",
  google: "Google",
};

export const DEVICE_TITLES: Record<Device, string> = {
  desktop: "ПК",
  mobile: "Мобильные",
  tablet: "Планшет",
};

/** Устройства, которые поддерживает поисковая система (у Google нет планшетов). */
export const ENGINE_DEVICES: Record<SearchEngine, readonly Device[]> = {
  yandex: ["desktop", "mobile", "tablet"],
  google: ["desktop", "mobile"],
};

export const SCOPE_TITLES: Record<FeatureScope, string> = {
  global: "Глобально",
  project: "Проект",
  profile: "Профиль",
  query_group: "Группа запросов",
};

export const SOURCE_TITLES: Record<FeatureSource, string> = {
  default: "по умолчанию",
  global: "глобально",
  project: "в проекте",
  profile: "в профиле",
  query_group: "в группе",
};

/** Название профиля по умолчанию — как на сервере: «Яндекс · ПК · Москва». */
export function profileTitle(engine: SearchEngine, device: Device, regionName: string): string {
  return `${ENGINE_TITLES[engine]} · ${DEVICE_TITLES[device]} · ${regionName.trim()}`;
}
