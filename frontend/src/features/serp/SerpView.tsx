// Просмотр выдачи: карточки по порядку, сайт подсвечен; ИИ-ответ с источниками; реклама.
import { Bot, ExternalLink, Megaphone, Puzzle } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { WithTooltip } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import type { AdOut, AiAnswerOut, SerpCardOut } from "@/types/api";

/** Значки типов карточек (органика — без значка). */
const CARD_TYPE_ICONS: Record<string, { icon: typeof Bot; title: string }> = {
  ad: { icon: Megaphone, title: "Реклама" },
  ai: { icon: Bot, title: "ИИ-ответ" },
  block: { icon: Puzzle, title: "Колдунщик (блок поисковой системы)" },
};

function CardRow({ card }: { card: SerpCardOut }) {
  const special = CARD_TYPE_ICONS[card.card_type];
  const Icon = special?.icon;
  return (
    <li
      className={cn(
        "grid grid-cols-[3.5rem_1fr] gap-3 rounded-md px-2 py-2",
        card.is_site && "bg-primary/10 ring-1 ring-primary/40",
      )}
    >
      <div className="text-right text-sm tabular-nums">
        {card.organic_position !== null && card.organic_position !== undefined ? (
          <WithTooltip
            content={`Позиция среди органики: ${card.organic_position}\nФактическая: ${card.actual_position}`}
          >
            <span className="font-semibold">{card.organic_position}</span>
          </WithTooltip>
        ) : (
          special &&
          Icon && (
            <WithTooltip content={`${special.title}\nФактическая позиция: ${card.actual_position}`}>
              <span
                className="inline-flex text-muted-foreground"
                role="img"
                aria-label={special.title}
              >
                <Icon className="size-4" />
              </span>
            </WithTooltip>
          )
        )}
        <div className="text-xs text-muted-foreground">({card.actual_position})</div>
      </div>
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className="truncate font-medium">
            {card.title ?? card.name ?? special?.title ?? card.domain ?? "—"}
          </span>
          {card.is_site && <Badge>ваш сайт</Badge>}
        </div>
        {card.url && (
          <a
            href={card.url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex max-w-full items-center gap-1 truncate text-xs text-success hover:underline"
          >
            <span className="truncate">{card.url}</span>
            <ExternalLink className="size-3 shrink-0" />
          </a>
        )}
        {card.passage && (
          <p className="line-clamp-2 text-xs text-muted-foreground">{card.passage}</p>
        )}
      </div>
    </li>
  );
}

function AiAnswerBlock({ answer }: { answer: AiAnswerOut }) {
  return (
    <section className="grid gap-2 rounded-md border p-3">
      <h4 className="flex items-center gap-2 text-sm font-semibold">
        <Bot className="size-4" />
        ИИ-ответ
      </h4>
      <p className="max-h-48 overflow-y-auto text-sm whitespace-pre-wrap">{answer.markdown}</p>
      {answer.sources.length > 0 && (
        <div className="grid gap-1">
          <p className="text-xs font-medium text-muted-foreground">Источники:</p>
          <ol className="grid list-decimal gap-0.5 pl-5 text-xs">
            {answer.sources.map((source, index) => (
              <li key={`${source.url ?? source.domain ?? ""}-${index}`}>
                <span className={cn(source.is_site && "font-semibold text-primary")}>
                  {source.title ?? source.domain ?? source.url}
                </span>
                {source.domain && <span className="text-muted-foreground"> — {source.domain}</span>}
                {source.is_site && (
                  <Badge className="ml-2" variant="success">
                    ваш сайт
                  </Badge>
                )}
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
}

function AdsBlock({ ads }: { ads: readonly AdOut[] }) {
  return (
    <section className="grid gap-2 rounded-md border p-3">
      <h4 className="flex items-center gap-2 text-sm font-semibold">
        <Megaphone className="size-4" />
        Реклама: {ads.length}
      </h4>
      <ul className="grid gap-2 text-sm">
        {ads.map((ad, index) => (
          <li
            key={`${ad.page ?? 0}-${ad.slot ?? index}`}
            className={cn(ad.is_site && "font-semibold")}
          >
            <span className="text-muted-foreground">
              {ad.page !== null && ad.page !== undefined ? `стр. ${ad.page + 1}, ` : ""}№{" "}
              {ad.slot ?? "—"}:
            </span>{" "}
            {ad.title ?? ad.domain}
            {ad.domain && <span className="text-xs text-muted-foreground"> — {ad.domain}</span>}
            {ad.description && (
              <p className="line-clamp-2 text-xs font-normal text-muted-foreground">
                {ad.description}
              </p>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

interface SerpViewProps {
  cards: readonly SerpCardOut[];
  aiAnswer: AiAnswerOut | null | undefined;
  ads: readonly AdOut[];
}

export function SerpView({ cards, aiAnswer, ads }: SerpViewProps) {
  const [organicOnly, setOrganicOnly] = useState(false);
  const shown = organicOnly ? cards.filter((card) => card.card_type === "organic") : cards;

  return (
    <div className="grid gap-3">
      {aiAnswer && <AiAnswerBlock answer={aiAnswer} />}
      {ads.length > 0 && <AdsBlock ads={ads} />}
      <div className="flex items-center justify-between">
        <h4 className="text-sm font-semibold">Выдача: {shown.length}</h4>
        <Label className="font-normal">
          <Checkbox
            checked={organicOnly}
            onCheckedChange={(checked) => {
              setOrganicOnly(checked === true);
            }}
          />
          Только органика
        </Label>
      </div>
      <ol className="grid gap-1">
        {shown.map((card) => (
          <CardRow key={card.actual_position} card={card} />
        ))}
      </ol>
    </div>
  );
}
