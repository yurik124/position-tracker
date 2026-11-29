// Конструктор профилей: регионы (с поиском) × устройства → сразу несколько профилей.
import { X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useCreateProfiles, useProfileDefaults, useSaveProfileDefaults } from "@/api/projects";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { DEVICE_TITLES, DEVICES, ENGINE_TITLES, ENGINES } from "@/lib/labels";
import type {
  BuilderRegion,
  Device,
  ProfileBatchOut,
  ProfileDefaults,
  ProfileOut,
  SearchEngine,
} from "@/types/api";

import { PLANNED_STATUS_TITLES, planProfiles } from "./profile-plan";
import { RegionSearch } from "./RegionSearch";

/** Глубина выдачи: страниц по 10 результатов (ограничение jsonseo). */
export const MIN_DEPTH = 1;
export const MAX_DEPTH = 20;

interface ProfileBuilderDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  projectId: number;
  existing: readonly ProfileOut[];
}

export function ProfileBuilderDialog({
  open,
  onOpenChange,
  projectId,
  existing,
}: ProfileBuilderDialogProps) {
  const defaults = useProfileDefaults();
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Конструктор профилей</DialogTitle>
          <DialogDescription>
            Выберите регионы и устройства — профили создадутся для всех сочетаний. Например, Москва
            и Россия на ПК и мобильных — четыре профиля.
          </DialogDescription>
        </DialogHeader>
        {defaults.data ? (
          open && (
            <BuilderForm
              defaults={defaults.data}
              projectId={projectId}
              existing={existing}
              onDone={() => {
                onOpenChange(false);
              }}
            />
          )
        ) : (
          <Skeleton className="h-64 w-full" />
        )}
      </DialogContent>
    </Dialog>
  );
}

interface BuilderFormProps {
  defaults: ProfileDefaults;
  projectId: number;
  existing: readonly ProfileOut[];
  onDone: () => void;
}

function toggle<T>(items: readonly T[], item: T, on: boolean): T[] {
  return on ? [...items.filter((value) => value !== item), item] : items.filter((v) => v !== item);
}

function BuilderForm({ defaults, projectId, existing, onDone }: BuilderFormProps) {
  const create = useCreateProfiles(projectId);
  const saveDefaults = useSaveProfileDefaults();
  const [engines, setEngines] = useState<SearchEngine[]>(defaults.engines);
  const [devices, setDevices] = useState<Device[]>(defaults.devices);
  const [depth, setDepth] = useState(defaults.depth_pages);
  const [breakDomain, setBreakDomain] = useState(defaults.break_domain ?? false);
  const [regions, setRegions] = useState<BuilderRegion[]>([]);
  const [result, setResult] = useState<ProfileBatchOut | undefined>();

  const activeRegions = regions.filter((region) => engines.includes(region.engine));
  const plan = planProfiles(activeRegions, devices, existing);
  const newCount = plan.filter((item) => item.status === "new").length;
  const depthValid = Number.isInteger(depth) && depth >= MIN_DEPTH && depth <= MAX_DEPTH;

  const submit = () => {
    create.mutate(
      { regions: activeRegions, devices, depth_pages: depth, break_domain: breakDomain },
      {
        onSuccess: (data) => {
          toast.success(`Создано профилей: ${data.created.length}`);
          setResult(data);
        },
        onError: (error) => {
          toast.error(describeError(error));
        },
      },
    );
  };

  const storeDefaults = () => {
    saveDefaults.mutate(
      { engines, devices, depth_pages: depth, break_domain: breakDomain },
      {
        onSuccess: () => {
          toast.success("Значения по умолчанию сохранены");
        },
        onError: (error) => {
          toast.error(describeError(error));
        },
      },
    );
  };

  if (result) {
    return <BuilderResult result={result} onDone={onDone} />;
  }

  return (
    <div className="grid gap-5">
      <fieldset className="grid gap-2">
        <legend className="mb-2 text-sm font-medium">Поисковые системы и регионы</legend>
        {ENGINES.map((engine) => (
          <div key={engine} className="grid gap-2 rounded-md border p-3">
            <Label className="font-normal">
              <Checkbox
                checked={engines.includes(engine)}
                onCheckedChange={(checked) => {
                  setEngines(toggle(engines, engine, checked === true));
                }}
              />
              {ENGINE_TITLES[engine]}
            </Label>
            {engines.includes(engine) && (
              <>
                <div className="flex flex-wrap gap-1.5">
                  {regions
                    .filter((region) => region.engine === engine)
                    .map((region) => (
                      <Badge key={region.id} variant="secondary">
                        {region.name}
                        <button
                          type="button"
                          aria-label={`Убрать ${region.name}`}
                          onClick={() => {
                            setRegions(regions.filter((item) => item !== region));
                          }}
                        >
                          <X />
                        </button>
                      </Badge>
                    ))}
                </div>
                <RegionSearch
                  engine={engine}
                  onSelect={(region) => {
                    setRegions([...regions, { engine, id: region.id, name: region.name }]);
                  }}
                />
              </>
            )}
          </div>
        ))}
      </fieldset>

      <fieldset className="flex flex-wrap gap-4">
        <legend className="mb-2 text-sm font-medium">Устройства</legend>
        {DEVICES.map((device) => (
          <Label key={device} className="font-normal">
            <Checkbox
              checked={devices.includes(device)}
              onCheckedChange={(checked) => {
                setDevices(toggle(devices, device, checked === true));
              }}
            />
            {DEVICE_TITLES[device]}
            {device === "tablet" && <span className="text-muted-foreground">(только Яндекс)</span>}
          </Label>
        ))}
      </fieldset>

      <div className="flex flex-wrap items-end gap-6">
        <div className="grid gap-2">
          <Label htmlFor="builder-depth">Глубина, страниц по 10 результатов</Label>
          <Input
            id="builder-depth"
            type="number"
            className="w-28"
            min={MIN_DEPTH}
            max={MAX_DEPTH}
            value={Number.isNaN(depth) ? "" : depth}
            onChange={(event) => {
              setDepth(event.target.valueAsNumber);
            }}
          />
        </div>
        <Label className="font-normal">
          <Switch checked={breakDomain} onCheckedChange={setBreakDomain} />
          Экономный режим
        </Label>
      </div>
      {breakDomain && (
        <p className="text-sm text-muted-foreground">
          Экономный режим останавливает выдачу на сайте: дешевле, но не видно других страниц сайта и
          конкурентов ниже — не работают каннибализация, конкуренты, упущенные запросы и индекс
          шторма.
        </p>
      )}

      <div className="grid gap-2">
        <p className="text-sm font-medium">Будут созданы профили: {newCount}</p>
        {plan.length === 0 ? (
          <p className="text-sm text-muted-foreground">Добавьте хотя бы один регион.</p>
        ) : (
          <ul className="grid max-h-48 gap-1 overflow-y-auto text-sm">
            {plan.map((item, index) => (
              <li key={`${item.name}-${index}`} className="flex justify-between gap-2">
                <span className={item.status === "new" ? "" : "text-muted-foreground"}>
                  {item.name}
                </span>
                <Badge variant={item.status === "new" ? "success" : "outline"}>
                  {PLANNED_STATUS_TITLES[item.status]}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </div>

      <DialogFooter className="sm:justify-between">
        <Button
          variant="outline"
          disabled={
            saveDefaults.isPending || !depthValid || engines.length === 0 || devices.length === 0
          }
          onClick={storeDefaults}
        >
          Сохранить как значения по умолчанию
        </Button>
        <Button disabled={create.isPending || newCount === 0 || !depthValid} onClick={submit}>
          Создать профили
        </Button>
      </DialogFooter>
    </div>
  );
}

function BuilderResult({ result, onDone }: { result: ProfileBatchOut; onDone: () => void }) {
  return (
    <div className="grid gap-4">
      <p className="text-sm">Создано профилей: {result.created.length}.</p>
      {result.skipped.length > 0 && (
        <div className="grid gap-1">
          <p className="text-sm font-medium">Пропущено: {result.skipped.length}</p>
          <ul className="grid gap-1 text-sm text-muted-foreground">
            {result.skipped.map((item, index) => (
              <li key={`${item.name}-${index}`}>
                {item.name} — {item.reason}
              </li>
            ))}
          </ul>
        </div>
      )}
      <DialogFooter>
        <Button onClick={onDone}>Готово</Button>
      </DialogFooter>
    </div>
  );
}
