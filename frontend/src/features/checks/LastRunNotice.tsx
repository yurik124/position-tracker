// Последняя проверка проекта, если её можно продолжить: остановлена, прервана или с ошибками.
import { RotateCcw } from "lucide-react";
import { toast } from "sonner";

import { isActive, useCurrentRun, useProjectRuns, useResumeRun } from "@/api/checks";
import { describeError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { formatRub } from "@/lib/money";

import { canResume, RUN_STATUS_TITLES } from "./run-utils";

export function LastRunNotice({ projectId }: { projectId: number }) {
  const runs = useProjectRuns(projectId);
  const current = useCurrentRun();
  const resume = useResumeRun();
  const last = runs.data?.[0];

  if (last === undefined || isActive(current.data) || !canResume(last)) {
    return null;
  }
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-md border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm">
      <span>
        Последняя проверка {RUN_STATUS_TITLES[last.status]}: выполнено {last.tasks_done} из{" "}
        {last.tasks_total}
        {last.tasks_failed > 0 && `, с ошибкой ${last.tasks_failed}`}, стоимость{" "}
        {formatRub(last.actual_cost)}.{last.error && ` ${last.error}`}
      </span>
      <Button
        size="sm"
        variant="outline"
        disabled={resume.isPending}
        onClick={() => {
          resume.mutate(last.id, {
            onSuccess: () => {
              toast.success("Проверка продолжена");
            },
            onError: (error) => {
              toast.error(describeError(error));
            },
          });
        }}
      >
        <RotateCcw />
        Продолжить
      </Button>
    </div>
  );
}
