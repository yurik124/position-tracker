// jsonseo: баланс, поиск регионов, ключ API.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiGet, apiSend } from "@/api/client";
import type {
  ApiKeySaved,
  ApiKeyStatus,
  BalanceOut,
  RegionSearchResponse,
  SearchEngine,
} from "@/types/api";

/** Минимальная длина строки поиска региона (как на сервере). */
export const REGION_QUERY_MIN_LENGTH = 2;

const keys = {
  balance: ["jsonseo", "balance"] as const,
  apiKey: ["settings", "jsonseo-key"] as const,
};

/** Баланс jsonseo (бесплатный запрос). */
export function useBalance(enabled = true) {
  return useQuery({
    queryKey: keys.balance,
    queryFn: ({ signal }) => apiGet<BalanceOut>("/jsonseo/balance", signal),
    enabled,
  });
}

/** Поиск регионов (результаты кэшируются на сервере на 30 дней). */
export function useRegionSearch(engine: SearchEngine, name: string) {
  const query = name.trim();
  return useQuery({
    queryKey: ["jsonseo", "regions", engine, query.toLowerCase()],
    queryFn: ({ signal }) =>
      apiGet<RegionSearchResponse>(
        `/jsonseo/regions?${new URLSearchParams({ engine, name: query }).toString()}`,
        signal,
      ),
    enabled: query.length >= REGION_QUERY_MIN_LENGTH,
    staleTime: Infinity,
  });
}

/** Состояние ключа API (сам ключ не отдаётся). */
export function useApiKeyStatus() {
  return useQuery({
    queryKey: keys.apiKey,
    queryFn: ({ signal }) => apiGet<ApiKeyStatus>("/settings/jsonseo-key", signal),
  });
}

/** Проверка и сохранение ключа. */
export function useSaveApiKey() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (key: string) => apiSend<ApiKeySaved>("PUT", "/settings/jsonseo-key", { key }),
    onSuccess: (saved) => {
      queryClient.setQueryData(keys.apiKey, saved);
      queryClient.setQueryData(keys.balance, saved.balance);
    },
  });
}

/** Удаление ключа. */
export function useDeleteApiKey() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => apiSend<ApiKeyStatus>("DELETE", "/settings/jsonseo-key"),
    onSuccess: (status) => {
      queryClient.setQueryData(keys.apiKey, status);
      queryClient.removeQueries({ queryKey: keys.balance });
    },
  });
}
