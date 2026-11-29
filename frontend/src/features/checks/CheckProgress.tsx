// Полоса хода проверки внизу экрана: видна в любом разделе, пока проверка идёт.
import { useQueryClient } from "@tanstack/react-query";
import { LoaderCircle, Square } from "lucide-react";
import { useEffect, useRef } from "react";
import { toast } from "sonner";

import { checkKeys, isActive, useCurrentRun, useRunProgress, useStopRun } from "@/api/checks";
import { describeError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { formatRub } from "@/lib/money";
import type { CheckRunOut } from "@/types/api";

import { RUN_STATUS_TITLES } from "./run-utils";

/** Итог проверки для уведомления. */
function finishMessage(run: CheckRunOut): string {
  const parts = [
    `Проверка ${RUN_STATUS_TITLES[run.status]}: выполнено ${run.tasks_done} из ${run.tasks_total}`,
  ];
  if (run.tasks_failed > 0) {
    parts.push(`с ошибкой ${run.tasks_failed}`);
  }
  parts.push(`стоимость ${formatRub(run.actual_cost)}`);
  return parts.join(", ");
}

export function CheckProgress() {
  const queryClient = useQueryClient();
  const current = useCurrentRun();
  const runId = current.data?.id;
  const progress = useRunProgress(runId);
  const stop = useStopRun();
  const run = progress.data ?? current.data ?? undefined;
  const wasActive = useRef(false);

  // Проверка закончилась — сообщаем итог и обновляем позиции, историю и баланс.
  useEffect(() => {
    if (run === undefined) {
      return;
    }
    if (isActive(run)) {
      wasActive.current = true;
      return;
    }
    if (!wasActive.current) {
      return;
    }
    wasActive.current = false;
    if (run.status === "done" && run.tasks_failed === 0) {
      toast.success(finishMessage(run));
    } else {
      toast.warning(run.error ? `${finishMessage(run)}. ${run.error}` : finishMessage(run));
    }
    queryClient.setQueryData(checkKeys.current, null);
    void Promise.all([
      queryClient.invalidateQueries({ queryKey: ["projects", run.project_id, "positions"] }),
      queryClient.invalidateQueries({ queryKey: checkKeys.projectRuns(run.project_id) }),
      queryClient.invalidateQueries({ queryKey: ["jsonseo", "balance"] }),
    ]);
  }, [run, queryClient]);

  if (run === undefined || !isActive(run)) {
    return null;
  }
  const finished = run.tasks_done + run.tasks_failed;
  const percent = run.tasks_total > 0 ? Math.round((finished / run.tasks_total) * 100) : 0;

  return (
    <div
      className="flex shrink-0 items-center gap-4 border-t bg-muted/40 px-6 py-2 text-sm"
      role="status"
      aria-label="Ход проверки"
    >
      <LoaderCircle className="size-4 animate-spin" />
      <span>
        Проверка: {finished} из {run.tasks_total}
        {run.tasks_failed > 0 && (
          <span className="text-destructive"> (ошибок: {run.tasks_failed})</span>
        )}
      </span>
      <div className="h-2 flex-1 overflow-hidden rounded-full bg-muted">
        <div className="h-full bg-primary transition-all" style={{ width: `${percent}%` }} />
      </div>
      <span className="whitespace-nowrap text-muted-foreground">
        {formatRub(run.actual_cost)} из ≤ {formatRub(run.estimate_high)}
      </span>
      <Button
        variant="outline"
        size="sm"
        disabled={stop.isPending}
        onClick={() => {
          stop.mutate(run.id, {
            onSuccess: () => {
              toast.info("Останавливаю: начатые запросы доделываются");
            },
            onError: (error) => {
              toast.error(describeError(error));
            },
          });
        }}
      >
        <Square />
        Остановить
      </Button>
    </div>
  );
}
