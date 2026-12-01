// Форма быстрой проверки: запрос, ПС, устройство, регион, глубина, модули, стоимость.
import { MapPin, Zap } from "lucide-react";
import { useState, type FormEvent } from "react";

import { describeError } from "@/api/client";
import { useQuickEstimate } from "@/api/quick-checks";
import { DeviceIcon, EngineIcon } from "@/components/SearchIcons";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { RegionSearch } from "@/features/settings/RegionSearch";
import { DEVICE_TITLES, ENGINE_DEVICES, ENGINE_TITLES, ENGINES } from "@/lib/labels";
import { formatRange, formatRub } from "@/lib/money";
import { cn } from "@/lib/utils";
import type { QuickCheckIn } from "@/types/api";

/** Глубина быстрой проверки: страниц по 10 результатов (ограничение jsonseo). */
const MIN_DEPTH = 1;
const MAX_DEPTH = 20;

interface QuickCheckFormProps {
  projectId: number;
  initial: QuickCheckIn;
  pending: boolean;
  onSubmit: (params: QuickCheckIn) => void;
}

export function QuickCheckForm({ projectId, initial, pending, onSubmit }: QuickCheckFormProps) {
  const [params, setParams] = useState<QuickCheckIn>(initial);
  const [changingRegion, setChangingRegion] = useState(initial.region_name === "");
  const depthValid =
    Number.isInteger(params.depth_pages) &&
    params.depth_pages >= MIN_DEPTH &&
    params.depth_pages <= MAX_DEPTH;
  const ready = params.text.trim() !== "" && params.region_name !== "" && depthValid;
  const estimate = useQuickEstimate(projectId, params, params.region_name !== "" && depthValid);
  const blocked = !ready || estimate.data?.affordable === false || pending;

  const update = (changes: Partial<QuickCheckIn>) => {
    setParams((current) => ({ ...current, ...changes }));
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!blocked) {
      onSubmit({ ...params, text: params.text.trim() });
    }
  };

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <div className="grid gap-2">
        <Label htmlFor="quick-text">Запрос</Label>
        <Input
          id="quick-text"
          autoFocus
          value={params.text}
          placeholder="купить ноутбук"
          onChange={(event) => {
            update({ text: event.target.value });
          }}
        />
      </div>

      <div className="flex flex-wrap items-end gap-6">
        <fieldset className="grid gap-2">
          <legend className="mb-2 text-sm font-medium">Поисковая система</legend>
          <div className="flex gap-1">
            {ENGINES.map((engine) => (
              <Button
                key={engine}
                type="button"
                variant={params.engine === engine ? "secondary" : "ghost"}
                size="sm"
                aria-pressed={params.engine === engine}
                onClick={() => {
                  // У другой ПС свои коды регионов — регион выбирается заново.
                  const device = ENGINE_DEVICES[engine].includes(params.device)
                    ? params.device
                    : "desktop";
                  update({ engine, device, region_id: 0, region_name: "" });
                  setChangingRegion(true);
                }}
              >
                <EngineIcon engine={engine} />
                {ENGINE_TITLES[engine]}
              </Button>
            ))}
          </div>
        </fieldset>
        <fieldset className="grid gap-2">
          <legend className="mb-2 text-sm font-medium">Устройство</legend>
          <div className="flex gap-1">
            {ENGINE_DEVICES[params.engine].map((device) => (
              <Button
                key={device}
                type="button"
                variant={params.device === device ? "secondary" : "ghost"}
                size="sm"
                aria-pressed={params.device === device}
                aria-label={DEVICE_TITLES[device]}
                onClick={() => {
                  update({ device });
                }}
              >
                <DeviceIcon device={device} className="text-current" />
              </Button>
            ))}
          </div>
        </fieldset>
        <div className="grid gap-2">
          <Label htmlFor="quick-depth">Глубина, стр.</Label>
          <Input
            id="quick-depth"
            type="number"
            className="h-8 w-20"
            min={MIN_DEPTH}
            max={MAX_DEPTH}
            value={Number.isNaN(params.depth_pages) ? "" : params.depth_pages}
            onChange={(event) => {
              update({ depth_pages: event.target.valueAsNumber });
            }}
          />
        </div>
      </div>

      <div className="grid gap-2">
        <span className="text-sm font-medium">Регион</span>
        {changingRegion ? (
          <RegionSearch
            engine={params.engine}
            onSelect={(region) => {
              update({ region_id: region.id, region_name: region.name });
              setChangingRegion(false);
            }}
          />
        ) : (
          <div className="flex items-center gap-2 text-sm">
            <MapPin className="size-4 text-muted-foreground" />
            {params.region_name} <span className="text-muted-foreground">({params.region_id})</span>
            <Button
              type="button"
              variant="link"
              size="sm"
              onClick={() => {
                setChangingRegion(true);
              }}
            >
              изменить
            </Button>
          </div>
        )}
      </div>

      <div className="flex flex-wrap gap-6">
        <Label className="font-normal">
          <Checkbox
            checked={params.ai}
            onCheckedChange={(checked) => {
              update({ ai: checked === true });
            }}
          />
          ИИ-ответ
        </Label>
        <Label className="font-normal">
          <Checkbox
            checked={params.ads}
            onCheckedChange={(checked) => {
              update({ ads: checked === true });
            }}
          />
          Реклама
        </Label>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
        <div className="text-sm">
          {estimate.isError ? (
            <span className="text-destructive">{describeError(estimate.error)}</span>
          ) : estimate.data ? (
            <>
              <span>Стоимость: {formatRange(estimate.data.cost)}</span>
              <span className="text-muted-foreground">
                {" "}
                · баланс{" "}
                {estimate.data.balance === null || estimate.data.balance === undefined
                  ? "неизвестен"
                  : formatRub(estimate.data.balance)}
              </span>
              {estimate.data.affordable === false && (
                <span className="block text-destructive">Баланса не хватает</span>
              )}
            </>
          ) : (
            <span className="text-muted-foreground">Выберите регион — покажу стоимость</span>
          )}
        </div>
        <Button type="submit" disabled={blocked} className={cn(pending && "animate-pulse")}>
          <Zap />
          {pending
            ? "Проверяю…"
            : estimate.data
              ? `Проверить — до ${formatRub(estimate.data.cost.high)}`
              : "Проверить"}
        </Button>
      </div>
    </form>
  );
}
