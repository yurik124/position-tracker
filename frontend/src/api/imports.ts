// Импорт запросов из CSV/XLSX: предпросмотр файла и импорт по сопоставлению колонок.
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiSend, apiUpload } from "@/api/client";
import { queryKeys } from "@/api/queries";
import type { ImportIn, ImportPreview, ImportResult } from "@/types/api";

/** Загрузка файла и предпросмотр (файл ждёт импорта на сервере до часа). */
export function usePreviewImport(projectId: number) {
  return useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return apiUpload<ImportPreview>(`/projects/${projectId}/import/preview`, form);
    },
  });
}

/** Импорт загруженного файла. */
export function useRunImport(projectId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: ImportIn) =>
      apiSend<ImportResult>("POST", `/projects/${projectId}/import`, data),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.project(projectId) }),
        queryClient.invalidateQueries({ queryKey: ["projects"], exact: true }),
      ]),
  });
}
