// Запросы проекта, группы, теги, приоритеты и последние позиции.
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiGet, apiSend } from "@/api/client";
import type {
  BulkActionIn,
  BulkResult,
  GroupOut,
  LatestPositionOut,
  PriorityOut,
  QueriesAddIn,
  QueriesAddResult,
  QueryOut,
  QueryPage,
  QuerySort,
  QueryUpdateIn,
  TagCountOut,
} from "@/types/api";

/** Фильтры списка запросов (как параметры GET /projects/{id}/queries). */
export interface QueryFilters {
  search?: string;
  groupId?: number;
  noGroup?: boolean;
  tagId?: number;
  profileId?: number;
  priorityId?: number;
  sort?: QuerySort;
  offset?: number;
  limit?: number;
}

function filtersToParams(filters: QueryFilters): string {
  const params = new URLSearchParams();
  const entries: [string, string | number | boolean | undefined][] = [
    ["search", filters.search?.trim() || undefined],
    ["group_id", filters.groupId],
    ["no_group", filters.noGroup || undefined],
    ["tag_id", filters.tagId],
    ["profile_id", filters.profileId],
    ["priority_id", filters.priorityId],
    ["sort", filters.sort],
    ["offset", filters.offset],
    ["limit", filters.limit],
  ];
  for (const [name, value] of entries) {
    if (value !== undefined) {
      params.set(name, String(value));
    }
  }
  return params.toString();
}

/** Всё, что зависит от запросов проекта, — обновляется после их изменения. */
export const queryKeys = {
  project: (projectId: number) => ["projects", projectId, "queries"] as const,
  list: (projectId: number, filters: QueryFilters) =>
    ["projects", projectId, "queries", "list", filters] as const,
  groups: (projectId: number) => ["projects", projectId, "queries", "groups"] as const,
  tags: (projectId: number) => ["projects", projectId, "queries", "tags"] as const,
  positions: (projectId: number) => ["projects", projectId, "positions"] as const,
};

/** Страница запросов по фильтрам (прошлая страница видна, пока грузится новая). */
export function useQueryList(projectId: number, filters: QueryFilters) {
  return useQuery({
    queryKey: queryKeys.list(projectId, filters),
    queryFn: ({ signal }) =>
      apiGet<QueryPage>(`/projects/${projectId}/queries?${filtersToParams(filters)}`, signal),
    placeholderData: keepPreviousData,
  });
}

/** Группы проекта с числом запросов. */
export function useGroups(projectId: number) {
  return useQuery({
    queryKey: queryKeys.groups(projectId),
    queryFn: ({ signal }) => apiGet<GroupOut[]>(`/projects/${projectId}/groups`, signal),
  });
}

/** Теги проекта с числом запросов. */
export function useTags(projectId: number) {
  return useQuery({
    queryKey: queryKeys.tags(projectId),
    queryFn: ({ signal }) => apiGet<TagCountOut[]>(`/projects/${projectId}/tags`, signal),
  });
}

/** Уровни приоритета. */
export function usePriorities() {
  return useQuery({
    queryKey: ["priorities"],
    queryFn: ({ signal }) => apiGet<PriorityOut[]>("/priorities", signal),
    staleTime: Infinity,
  });
}

/** Последние позиции всех пар «запрос × профиль» проекта. */
export function useLatestPositions(projectId: number) {
  return useQuery({
    queryKey: queryKeys.positions(projectId),
    queryFn: ({ signal }) =>
      apiGet<LatestPositionOut[]>(`/projects/${projectId}/positions`, signal),
  });
}

/** Обновить списки запросов, групп, тегов и счётчики проектов. */
function useInvalidateQueries(projectId: number) {
  const queryClient = useQueryClient();
  return async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.project(projectId) }),
      queryClient.invalidateQueries({ queryKey: ["projects"], exact: true }),
      queryClient.invalidateQueries({ queryKey: ["projects", projectId, "profiles"] }),
    ]);
  };
}

/** Добавление запросов списком. */
export function useAddQueries(projectId: number) {
  const invalidate = useInvalidateQueries(projectId);
  return useMutation({
    mutationFn: (data: QueriesAddIn) =>
      apiSend<QueriesAddResult>("POST", `/projects/${projectId}/queries`, data),
    onSuccess: invalidate,
  });
}

/** Изменение запроса. */
export function useUpdateQuery(projectId: number) {
  const invalidate = useInvalidateQueries(projectId);
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: QueryUpdateIn }) =>
      apiSend<QueryOut>("PUT", `/queries/${id}`, data),
    onSuccess: invalidate,
  });
}

/** Массовое действие над запросами. */
export function useBulkAction(projectId: number) {
  const invalidate = useInvalidateQueries(projectId);
  return useMutation({
    mutationFn: (data: BulkActionIn) =>
      apiSend<BulkResult>("POST", `/projects/${projectId}/queries/bulk`, data),
    onSuccess: invalidate,
  });
}
