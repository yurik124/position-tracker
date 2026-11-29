// Оценка стоимости перед проверкой (раздел 7.1 инструкции) и запуск.
import { AlertTriangle } from "lucide-react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useEstimate, useStartCheck } from "@/api/checks";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatRange, formatRub } from "@/lib/money";
import type { CheckEstimateOut, CheckTarget } from "@/types/api";

interface CheckDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  projectId: number;
  target: CheckTarget;
  /** Что проверяется: «все запросы» или «выбранные (5)». */
  scopeLabel: string;
}

export function CheckDialog({
  open,
  onOpenChange,
  projectId,
  target,
  scopeLabel,
}: CheckDialogProps) {
  const estimate = useEstimate(projectId, target, open);
  const start = useStartCheck(projectId);

  const run = () => {
    start.mutate(target, {
      onSuccess: () => {
        toast.success("Проверка запущена");
        onOpenChange(false);
      },
      onError: (error) => {
        toast.error(describeError(error));
      },
    });
  };

  const data = estimate.data;
  const blocked = data === undefined || data.tasks === 0 || data.affordable === false;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Проверка позиций</DialogTitle>
          <DialogDescription>Проверяются {scopeLabel}. Стоимость — до запуска.</DialogDescription>
        </DialogHeader>
        {estimate.isLoading ? (
          <Skeleton className="h-48 w-full" />
        ) : estimate.isError ? (
          <p className="text-sm text-destructive">{describeError(estimate.error)}</p>
        ) : data ? (
          <EstimateDetails data={data} />
        ) : null}
        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => {
              onOpenChange(false);
            }}
          >
            Отмена
          </Button>
          <Button disabled={blocked || start.isPending} onClick={run}>
            Запустить
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function EstimateDetails({ data }: { data: CheckEstimateOut }) {
  if (data.tasks === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        Нечего проверять: у выбранных запросов нет активных профилей.
      </p>
    );
  }
  return (
    <div className="grid gap-4 text-sm">
      <p>
        Запросов: {data.queries}, пар «запрос × профиль»: {data.tasks}.
      </p>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Профиль</TableHead>
            <TableHead className="text-right">Запросов</TableHead>
            <TableHead className="text-right">Глубина</TableHead>
            <TableHead>Модули</TableHead>
            <TableHead className="text-right">Стоимость</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {data.profiles.map((profile) => (
            <TableRow key={profile.profile_id}>
              <TableCell>{profile.name}</TableCell>
              <TableCell className="text-right">{profile.queries}</TableCell>
              <TableCell className="text-right">{profile.depth_pages} стр.</TableCell>
              <TableCell className="space-x-1">
                {profile.ai && <Badge variant="secondary">ИИ-ответы</Badge>}
                {profile.ads && <Badge variant="secondary">реклама</Badge>}
              </TableCell>
              <TableCell className="text-right whitespace-nowrap">
                {formatRange(profile.cost)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <dl className="grid grid-cols-[1fr_auto] gap-x-6 gap-y-1">
        <dt>Позиции</dt>
        <dd className="text-right">{formatRange(data.positions)}</dd>
        <dt>ИИ-ответы</dt>
        <dd className="text-right">{formatRange(data.ai_answers)}</dd>
        <dt>Реклама</dt>
        <dd className="text-right">{formatRange(data.ads)}</dd>
        <dt className="font-semibold">Итого</dt>
        <dd className="text-right font-semibold">{formatRange(data.total)}</dd>
        <dt>Баланс jsonseo</dt>
        <dd className="text-right">
          {data.balance === null || data.balance === undefined
            ? "неизвестен"
            : formatRub(data.balance)}
        </dd>
      </dl>
      {data.balance_error && (
        <p className="flex items-start gap-2 text-destructive">
          <AlertTriangle className="mt-0.5 size-4 shrink-0" />
          Баланс узнать не удалось: {data.balance_error}
        </p>
      )}
      {data.affordable === false && (
        <p className="flex items-start gap-2 text-destructive">
          <AlertTriangle className="mt-0.5 size-4 shrink-0" />
          Баланса не хватает на худший случай. Пополните баланс или уменьшите проверку (меньше
          запросов, профилей или глубины, выключите модули).
        </p>
      )}
      <p className="text-xs text-muted-foreground">
        «От» — если выдача закончится на первой странице, ИИ-ответа и рекламы не будет; «до» —
        полная глубина со всеми модулями. Фактическая стоимость будет видна после проверки.
      </p>
    </div>
  );
}
