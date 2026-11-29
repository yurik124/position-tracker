// Проверки позиций: оценка стоимости, запуск, ход проверки, остановка и продолжение.
import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { API_PREFIX, apiGet, apiSend } from "@/api/client";
import type { CheckEstimateOut, CheckRunOut, CheckRunStatus, CheckTarget } from "@/types/api";

/** Состояния идущей проверки. */
export const ACTIVE_STATUSES: ReadonlySet<CheckRunStatus> = new Set(["queued", "running"]);
/** Как часто спрашивать сервер, не началась ли проверка (например, по расписанию), мс. */
const CURRENT_POLL_MS = 5_000;
/** Опрос хода проверки, если браузер не поддерживает SSE, мс. */
const RUN_POLL_MS = 1_000;

export const checkKeys = {
  current: ["checks", "current"] as const,
  run: (runId: number) => ["checks", runId] as const,
  projectRuns: (projectId: number) => ["projects", projectId, "checks"] as const,
};

export function isActive(run: CheckRunOut | null | undefined): boolean {
  return run !== null && run !== undefined && ACTIVE_STATUSES.has(run.status);
}

/** Оценка стоимости проверки (бесплатно: баланс jsonseo тоже бесплатный). */
export function useEstimate(projectId: number, target: CheckTarget, enabled: boolean) {
  return useQuery({
    queryKey: ["projects", projectId, "estimate", target],
    queryFn: () =>
      apiSend<CheckEstimateOut>("POST", `/projects/${projectId}/checks/estimate`, target),
    enabled,
    staleTime: 0,
    gcTime: 0,
  });
}

/** Запомнить запуск в кэше: идущий и по ID. */
function rememberRun(queryClient: QueryClient, run: CheckRunOut): void {
  queryClient.setQueryData(checkKeys.run(run.id), run);
  queryClient.setQueryData(checkKeys.current, run);
}

/** Запуск проверки. */
export function useStartCheck(projectId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (target: CheckTarget) =>
      apiSend<CheckRunOut>("POST", `/projects/${projectId}/checks`, target),
    onSuccess: (run) => {
      rememberRun(queryClient, run);
    },
  });
}

/** Продолжение остановленной или прерванной проверки. */
export function useResumeRun() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (runId: number) => apiSend<CheckRunOut>("POST", `/checks/${runId}/resume`),
    onSuccess: (run) => {
      rememberRun(queryClient, run);
    },
  });
}

/** Остановка проверки: начатые задачи доделываются. */
export function useStopRun() {
  return useMutation({
    mutationFn: (runId: number) => apiSend<CheckRunOut>("POST", `/checks/${runId}/stop`),
  });
}

/** Идущая проверка (или `null`). */
export function useCurrentRun() {
  return useQuery({
    queryKey: checkKeys.current,
    queryFn: ({ signal }) => apiGet<CheckRunOut | null>("/checks/current", signal),
    refetchInterval: CURRENT_POLL_MS,
  });
}

/** Последние проверки проекта (сначала новые). */
export function useProjectRuns(projectId: number) {
  return useQuery({
    queryKey: checkKeys.projectRuns(projectId),
    queryFn: ({ signal }) => apiGet<CheckRunOut[]>(`/projects/${projectId}/checks`, signal),
  });
}

/**
 * Ход проверки в реальном времени: события SSE складываются в кэш запроса.
 * Без поддержки SSE (например, в тестах) — опрос раз в секунду.
 */
export function useRunProgress(runId: number | undefined) {
  const queryClient = useQueryClient();
  const sse = typeof EventSource !== "undefined";
  const query = useQuery({
    queryKey: checkKeys.run(runId ?? 0),
    queryFn: ({ signal }) => apiGet<CheckRunOut>(`/checks/${runId}`, signal),
    enabled: runId !== undefined,
    refetchInterval: (state) => (!sse && isActive(state.state.data) ? RUN_POLL_MS : false),
  });

  useEffect(() => {
    if (runId === undefined || !sse) {
      return;
    }
    const source = new EventSource(`${API_PREFIX}/checks/${runId}/events`);
    source.addEventListener("progress", (event: MessageEvent<string>) => {
      const run = JSON.parse(event.data) as CheckRunOut;
      queryClient.setQueryData(checkKeys.run(runId), run);
      if (!isActive(run)) {
        source.close();
      }
    });
    source.onerror = () => {
      // Соединение оборвалось (сервер перезапущен) — данные возьмёт обычный запрос.
      source.close();
      void queryClient.invalidateQueries({ queryKey: checkKeys.run(runId) });
    };
    return () => {
      source.close();
    };
  }, [runId, sse, queryClient]);

  return query;
}
