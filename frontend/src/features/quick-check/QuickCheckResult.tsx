// Результат быстрой проверки: позиция, найденная страница, стоимость и вся выдача.
import { Bot, ListPlus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useAddQueries } from "@/api/queries";
import { DeviceIcon, EngineIcon } from "@/components/SearchIcons";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SerpView } from "@/features/serp/SerpView";
import { formatDateTime } from "@/lib/dates";
import { formatRub } from "@/lib/money";
import type { QuickCheckOut } from "@/types/api";

/** Результатов на странице выдачи — для «не найден в топ-N». */
const RESULTS_PER_PAGE = 10;

export function QuickCheckResult({
  check,
  projectId,
}: {
  check: QuickCheckOut;
  projectId: number;
}) {
  const add = useAddQueries(projectId);
  const [added, setAdded] = useState(false);
  const found = check.organic_position !== null && check.organic_position !== undefined;

  const track = () => {
    add.mutate(
      { texts: [check.text] },
      {
        onSuccess: (result) => {
          setAdded(true);
          toast.success(
            result.added > 0
              ? "Запрос добавлен в отслеживание — во все активные профили"
              : "Запрос уже отслеживается",
          );
        },
        onError: (error) => {
          toast.error(describeError(error));
        },
      },
    );
  };

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-start justify-between gap-4 rounded-md border p-4">
        <div className="grid gap-1">
          <p className="text-lg font-semibold">{check.text}</p>
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <EngineIcon engine={check.engine} />
            <DeviceIcon device={check.device} />
            {check.region_name} · глубина {check.depth_pages} стр. ·{" "}
            {formatDateTime(check.checked_at)} · {formatRub(check.cost)}
          </p>
          {check.url && (
            <a
              href={check.url}
              target="_blank"
              rel="noreferrer"
              className="truncate text-sm text-success hover:underline"
            >
              {check.url}
            </a>
          )}
          <div className="flex flex-wrap gap-2 pt-1">
            {check.has_ai_answer && (
              <Badge variant={check.cited_in_ai ? "success" : "outline"}>
                <Bot />
                {check.cited_in_ai ? "сайт в ИИ-ответе" : "ИИ-ответ без сайта"}
              </Badge>
            )}
            {check.site_in_ads && <Badge variant="secondary">сайт в рекламе</Badge>}
          </div>
        </div>
        <div className="text-right">
          {found ? (
            <>
              <div className="text-4xl font-bold tabular-nums">{check.organic_position}</div>
              <div className="text-xs text-muted-foreground">
                фактическая: {check.actual_position}
              </div>
            </>
          ) : (
            <div className="text-lg font-semibold text-muted-foreground">
              не найден в топ-{check.depth_pages * RESULTS_PER_PAGE}
            </div>
          )}
          {!check.tracked && !added && (
            <Button className="mt-2" size="sm" disabled={add.isPending} onClick={track}>
              <ListPlus />
              Добавить в отслеживание
            </Button>
          )}
        </div>
      </div>
      <SerpView cards={check.cards} aiAnswer={check.ai_answer} ads={check.advertisements} />
    </div>
  );
}
