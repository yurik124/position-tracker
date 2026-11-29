// Проекты и профили проверки: запросы и хуки TanStack Query.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiGet, apiSend } from "@/api/client";
import type {
  ProfileBatchIn,
  ProfileBatchOut,
  ProfileDefaults,
  ProfileIn,
  ProfileOut,
  ProjectIn,
  ProjectOut,
} from "@/types/api";

export const projectKeys = {
  all: ["projects"] as const,
  profiles: (projectId: number) => ["projects", projectId, "profiles"] as const,
  profileDefaults: ["settings", "profile-defaults"] as const,
};

/** Все проекты. */
export function useProjects() {
  return useQuery({
    queryKey: projectKeys.all,
    queryFn: ({ signal }) => apiGet<ProjectOut[]>("/projects", signal),
  });
}

/** Создание или изменение проекта (`id` не задан — создание). */
export function useSaveProject() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id?: number; data: ProjectIn }) =>
      id === undefined
        ? apiSend<ProjectOut>("POST", "/projects", data)
        : apiSend<ProjectOut>("PUT", `/projects/${id}`, data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: projectKeys.all }),
  });
}

/** Удаление проекта. */
export function useDeleteProject() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiSend<undefined>("DELETE", `/projects/${id}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: projectKeys.all }),
  });
}

/** Профили проекта (`projectId` не задан — запрос не выполняется). */
export function useProfiles(projectId: number | undefined) {
  return useQuery({
    queryKey: projectKeys.profiles(projectId ?? 0),
    queryFn: ({ signal }) => apiGet<ProfileOut[]>(`/projects/${projectId}/profiles`, signal),
    enabled: projectId !== undefined,
  });
}

/** После изменения профилей обновляются и профили, и счётчики проектов. */
function useInvalidateProfiles() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: projectKeys.all });
}

/** Изменение профиля. */
export function useUpdateProfile() {
  const invalidate = useInvalidateProfiles();
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: ProfileIn }) =>
      apiSend<ProfileOut>("PUT", `/profiles/${id}`, data),
    onSuccess: invalidate,
  });
}

/** Удаление профиля. */
export function useDeleteProfile() {
  const invalidate = useInvalidateProfiles();
  return useMutation({
    mutationFn: (id: number) => apiSend<undefined>("DELETE", `/profiles/${id}`),
    onSuccess: invalidate,
  });
}

/** Конструктор: профили для всех сочетаний «регион × устройство». */
export function useCreateProfiles(projectId: number) {
  const invalidate = useInvalidateProfiles();
  return useMutation({
    mutationFn: (data: ProfileBatchIn) =>
      apiSend<ProfileBatchOut>("POST", `/projects/${projectId}/profiles/batch`, data),
    onSuccess: invalidate,
  });
}

/** Значения конструктора по умолчанию. */
export function useProfileDefaults() {
  return useQuery({
    queryKey: projectKeys.profileDefaults,
    queryFn: ({ signal }) => apiGet<ProfileDefaults>("/settings/profile-defaults", signal),
  });
}

/** Сохранение значений конструктора по умолчанию. */
export function useSaveProfileDefaults() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: ProfileDefaults) =>
      apiSend<ProfileDefaults>("PUT", "/settings/profile-defaults", data),
    onSuccess: (data) => queryClient.setQueryData(projectKeys.profileDefaults, data),
  });
}
