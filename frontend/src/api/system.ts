// Служебные запросы: состояние сервера и версия.
import { useQuery } from "@tanstack/react-query";

import { apiGet } from "@/api/client";
import type { HealthResponse, VersionResponse } from "@/types/api";

/** Как часто перепроверять состояние сервера, мс. */
const HEALTH_REFETCH_INTERVAL_MS = 30_000;

/** Состояние сервера и БД (обновляется автоматически). */
export function useHealth() {
  return useQuery({
    queryKey: ["system", "health"],
    queryFn: ({ signal }) => apiGet<HealthResponse>("/health", signal),
    refetchInterval: HEALTH_REFETCH_INTERVAL_MS,
  });
}

/** Название и версия приложения (не меняются за время работы). */
export function useVersion() {
  return useQuery({
    queryKey: ["system", "version"],
    queryFn: ({ signal }) => apiGet<VersionResponse>("/version", signal),
    staleTime: Infinity,
  });
}
