// Помощники диалогов запросов.
import type { LatestPositionOut, ProfileOut } from "@/types/api";

/** Теги из строки: «коммерция; акции, ноутбуки» → три тега. */
export function parseTags(value: string): string[] {
  return value
    .split(/[;,]/)
    .map((tag) => tag.trim())
    .filter((tag) => tag !== "");
}

/** ID активных профилей — по умолчанию для новых запросов. */
export function activeProfileIds(profiles: readonly ProfileOut[]): number[] {
  return profiles.filter((profile) => profile.is_active !== false).map((profile) => profile.id);
}

/** Позиции по ключу «запрос:профиль». */
export type PositionMap = ReadonlyMap<string, LatestPositionOut>;

export function positionKey(queryId: number, profileId: number): string {
  return `${queryId}:${profileId}`;
}

export function buildPositionMap(positions: readonly LatestPositionOut[]): PositionMap {
  return new Map(positions.map((item) => [positionKey(item.query_id, item.profile_id), item]));
}

/** ID колонки позиций профиля. */
export function profileColumnId(profileId: number): string {
  return `profile-${profileId}`;
}
