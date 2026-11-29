// Модули-переключатели: значения на уровнях «глобально → проект → профиль».
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiGet, apiSend } from "@/api/client";
import type { Feature, FeatureScope, FeaturesResponse } from "@/types/api";

/** Контекст модулей: глобально, проект или профиль. */
export interface FeatureContext {
  projectId?: number;
  profileId?: number;
}

function featuresPath({ projectId, profileId }: FeatureContext): string {
  const params = new URLSearchParams();
  if (projectId !== undefined) {
    params.set("project_id", String(projectId));
  }
  if (profileId !== undefined) {
    params.set("profile_id", String(profileId));
  }
  const query = params.toString();
  return query ? `/features?${query}` : "/features";
}

/** Модули в контексте: итог, источник, значения на уровнях. */
export function useFeatures(context: FeatureContext) {
  return useQuery({
    queryKey: ["features", context.projectId ?? null, context.profileId ?? null],
    queryFn: ({ signal }) => apiGet<FeaturesResponse>(featuresPath(context), signal),
  });
}

/** Задать значение модуля на уровне (`enabled: null` — «как у родителя»). */
export function useSetFeature() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      scope,
      scopeId,
      feature,
      enabled,
    }: {
      scope: FeatureScope;
      scopeId: number;
      feature: Feature;
      enabled: boolean | null;
    }) => apiSend<FeaturesResponse>("PUT", `/features/${scope}/${scopeId}/${feature}`, { enabled }),
    // Значение на одном уровне меняет итог на всех нижних — обновляем все контексты.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["features"] }),
  });
}
