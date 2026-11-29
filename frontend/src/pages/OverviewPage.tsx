// Обзор. Пока — состояние программы; KPI и графики появятся на следующих этапах.
import { CheckCircle2, XCircle } from "lucide-react";

import { useHealth, useVersion } from "@/api/system";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { HealthStatus } from "@/types/api";

function StatusLine({ label, status }: { label: string; status: HealthStatus | undefined }) {
  const ok = status === "ok";
  const Icon = ok ? CheckCircle2 : XCircle;
  return (
    <div className="flex items-center justify-between py-1.5 text-sm">
      <span>{label}</span>
      {status === undefined ? (
        <Skeleton className="h-4 w-20" />
      ) : (
        <span className={`flex items-center gap-1.5 ${ok ? "text-success" : "text-destructive"}`}>
          <Icon className="size-4" />
          {ok ? "работает" : "ошибка"}
        </span>
      )}
    </div>
  );
}

export function OverviewPage() {
  const health = useHealth();
  const version = useVersion();
  const unreachable = health.isError;

  return (
    <div className="grid max-w-3xl gap-4 md:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>Состояние</CardTitle>
          <CardDescription>Проверяется каждые 30 секунд</CardDescription>
        </CardHeader>
        <CardContent>
          {unreachable ? (
            <p className="text-sm text-destructive">
              Сервер не отвечает. Запустите программу (run.bat) и обновите страницу.
            </p>
          ) : (
            <>
              <StatusLine label="Сервер" status={health.data?.status} />
              <StatusLine label="База данных" status={health.data?.database} />
            </>
          )}
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Программа</CardTitle>
          <CardDescription>Проверка позиций через API jsonseo.ru</CardDescription>
        </CardHeader>
        <CardContent className="text-sm">
          {version.data ? (
            <p>
              {version.data.name} <span className="font-medium">{version.data.version}</span>
            </p>
          ) : (
            <Skeleton className="h-4 w-32" />
          )}
          <p className="mt-2 text-muted-foreground">
            Проекты, запросы и проверки позиций появятся на этапе 3.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
