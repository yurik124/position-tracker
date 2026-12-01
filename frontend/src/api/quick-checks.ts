// Быстрая проверка одного запроса: стоимость, проверка, история.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiGet, apiSend } from "@/api/client";
import type { QuickCheckIn, QuickCheckOut, QuickCheckSummary, QuickEstimateOut } from "@/types/api";

const keys = {
  history: (projectId: number) => ["projects", projectId, "quick-checks"] as const,
  one: (checkId: number) => ["quick-checks", checkId] as const,
};

/** Стоимость быстрой проверки и баланс (бесплатно). */
export function useQuickEstimate(projectId: number, params: QuickCheckIn, enabled: boolean) {
  return useQuery({
    queryKey: ["projects", projectId, "quick-estimate", { ...params, text: "" }],
    // Текст на стоимость не влияет — оценка не пересчитывается на каждую букву.
    queryFn: () =>
      apiSend<QuickEstimateOut>("POST", `/projects/${projectId}/quick-checks/estimate`, {
        ...params,
        text: params.text.trim() || "оценка",
      }),
    enabled,
  });
}

/** Быстрая проверка (платная — только после показа стоимости). */
export function useRunQuick(projectId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (params: QuickCheckIn) =>
      apiSend<QuickCheckOut>("POST", `/projects/${projectId}/quick-checks`, params),
    onSuccess: (check) => {
      queryClient.setQueryData(keys.one(check.id), check);
      return Promise.all([
        queryClient.invalidateQueries({ queryKey: keys.history(projectId) }),
        queryClient.invalidateQueries({ queryKey: ["jsonseo", "balance"] }),
      ]);
    },
  });
}

/** Последние быстрые проверки проекта. */
export function useQuickHistory(projectId: number) {
  return useQuery({
    queryKey: keys.history(projectId),
    queryFn: ({ signal }) =>
      apiGet<QuickCheckSummary[]>(`/projects/${projectId}/quick-checks`, signal),
  });
}

/** Быстрая проверка с выдачей (`checkId` не задан — запрос не выполняется). */
export function useQuickCheckResult(checkId: number | undefined) {
  return useQuery({
    queryKey: keys.one(checkId ?? 0),
    queryFn: ({ signal }) => apiGet<QuickCheckOut>(`/quick-checks/${checkId}`, signal),
    enabled: checkId !== undefined,
    staleTime: Infinity,
  });
}
