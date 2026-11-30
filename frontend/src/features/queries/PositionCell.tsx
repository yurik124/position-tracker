// Позиция запроса в профиле: число, изменение к прошлой проверке, значки ИИ-ответа и рекламы.
import { Bot } from "lucide-react";

import { cn } from "@/lib/utils";
import type { LatestPositionOut } from "@/types/api";

/** Результатов на странице выдачи — для подсказки «не найден в топ-N». */
const RESULTS_PER_PAGE = 10;

const dateFormatter = new Intl.DateTimeFormat("ru-RU", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "Europe/Moscow",
});

function tooltip(position: LatestPositionOut): string {
  const lines = [`Проверено: ${dateFormatter.format(new Date(position.checked_at))}`];
  if (position.url) {
    lines.push(`Страница: ${position.url}`);
  }
  if (position.actual_position !== null && position.actual_position !== undefined) {
    lines.push(`Фактическая позиция (с рекламой и колдунщиками): ${position.actual_position}`);
  }
  if (position.has_previous) {
    lines.push(`Прошлая проверка: ${position.previous_position ?? "не найден"}`);
  }
  if (position.cited_in_ai) {
    lines.push("Сайт цитируется в ИИ-ответе");
  }
  if (position.site_in_ads) {
    lines.push("Сайт есть в рекламе");
  }
  return lines.join("\n");
}

export function PositionCell({ position }: { position: LatestPositionOut | undefined }) {
  if (position === undefined) {
    return (
      <span className="text-muted-foreground" title="Ещё не проверялся">
        ·
      </span>
    );
  }
  const found = position.organic_position !== null && position.organic_position !== undefined;
  const change = position.change ?? null;
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap" title={tooltip(position)}>
      {found ? (
        <span className="tabular-nums">
          <span className="font-medium">{position.organic_position}</span>
          {position.actual_position !== null && position.actual_position !== undefined && (
            <span className="ml-1 text-xs text-muted-foreground">({position.actual_position})</span>
          )}
        </span>
      ) : (
        <span className="text-muted-foreground">&gt;{position.depth_pages * RESULTS_PER_PAGE}</span>
      )}
      {change !== null && change !== 0 && (
        <span
          className={cn("text-xs tabular-nums", change > 0 ? "text-success" : "text-destructive")}
        >
          {change > 0 ? `▲${change}` : `▼${-change}`}
        </span>
      )}
      {position.cited_in_ai && <Bot className="size-3.5 text-muted-foreground" aria-label="ИИ" />}
    </span>
  );
}
