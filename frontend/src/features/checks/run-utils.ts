// Состояния проверки для интерфейса.
import { isActive } from "@/api/checks";
import type { CheckRunOut, CheckRunStatus } from "@/types/api";

export const RUN_STATUS_TITLES: Record<CheckRunStatus, string> = {
  queued: "в очереди",
  running: "идёт",
  done: "готово",
  stopped: "остановлена",
  interrupted: "прервана",
  failed: "сбой",
};

/** Есть ли что продолжать: невыполненные задачи или задачи с ошибкой. */
export function canResume(run: CheckRunOut): boolean {
  return !isActive(run) && run.tasks_done < run.tasks_total;
}
