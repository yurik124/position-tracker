// Окно быстрой проверки: открывается кнопкой в шапке, Ctrl+K или из строки таблицы.
import { ArrowLeft, Zap } from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useFeatures } from "@/api/features";
import { useProfiles } from "@/api/projects";
import { useQuickCheckResult, useQuickHistory, useRunQuick } from "@/api/quick-checks";
import { DeviceIcon, EngineIcon } from "@/components/SearchIcons";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime } from "@/lib/dates";
import { useCurrentProject } from "@/lib/project-context";
import { QuickCheckContext, type QuickCheckPrefill } from "@/lib/quick-check-context";
import type { QuickCheckIn } from "@/types/api";

import { QuickCheckForm } from "./QuickCheckForm";
import { QuickCheckResult } from "./QuickCheckResult";

/** Глубина по умолчанию, если в проекте нет профилей. */
const FALLBACK_DEPTH = 1;
/** Сколько последних проверок показывать под формой. */
const HISTORY_SHOWN = 8;

export function QuickCheckProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const [prefill, setPrefill] = useState<QuickCheckPrefill>({});
  // Каждое открытие — новая форма с новыми значениями.
  const [session, setSession] = useState(0);

  const openDialog = useCallback((value?: QuickCheckPrefill) => {
    setPrefill(value ?? {});
    setSession((current) => current + 1);
    setOpen(true);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        openDialog();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
    };
  }, [openDialog]);

  return (
    <QuickCheckContext.Provider value={openDialog}>
      {children}
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-3xl">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Zap className="size-5" />
              Быстрая проверка
            </DialogTitle>
            <DialogDescription>
              Один запрос — сразу, с полной выдачей. Сохраняется как разовая проверка и не
              смешивается с историей позиций.
            </DialogDescription>
          </DialogHeader>
          {open && <QuickCheckBody key={session} prefill={prefill} />}
        </DialogContent>
      </Dialog>
    </QuickCheckContext.Provider>
  );
}

function QuickCheckBody({ prefill }: { prefill: QuickCheckPrefill }) {
  const { project } = useCurrentProject();
  if (project === undefined) {
    return <p className="text-sm text-muted-foreground">Сначала создайте проект в настройках.</p>;
  }
  return <ProjectQuickCheck projectId={project.id} prefill={prefill} />;
}

function ProjectQuickCheck({
  projectId,
  prefill,
}: {
  projectId: number;
  prefill: QuickCheckPrefill;
}) {
  const profiles = useProfiles(projectId);
  // Параметры по умолчанию — из первого активного профиля проекта.
  const profile = (profiles.data ?? []).find((item) => item.is_active !== false);
  const features = useFeatures({ profileId: profile?.id });
  const run = useRunQuick(projectId);
  const [viewId, setViewId] = useState<number | undefined>();
  const result = useQuickCheckResult(viewId);
  const history = useQuickHistory(projectId);

  const initial = useMemo<QuickCheckIn | undefined>(() => {
    if (profiles.isLoading || (profile !== undefined && features.isLoading)) {
      return undefined;
    }
    const enabled = (feature: string) =>
      features.data?.features.find((item) => item.feature === feature)?.enabled ?? true;
    const sameEngine = prefill.engine === undefined || prefill.engine === profile?.engine;
    return {
      text: prefill.text ?? "",
      engine: prefill.engine ?? profile?.engine ?? "yandex",
      device: prefill.device ?? profile?.device ?? "desktop",
      region_id: prefill.regionId ?? (sameEngine ? (profile?.region_id ?? 0) : 0),
      region_name: prefill.regionName ?? (sameEngine ? (profile?.region_name ?? "") : ""),
      depth_pages: prefill.depthPages ?? profile?.depth_pages ?? FALLBACK_DEPTH,
      ai: enabled("ai_answers"),
      ads: enabled("ads"),
    };
  }, [prefill, profile, profiles.isLoading, features.isLoading, features.data]);

  if (viewId !== undefined) {
    return (
      <div className="grid gap-3">
        <Button
          variant="ghost"
          size="sm"
          className="w-fit"
          onClick={() => {
            setViewId(undefined);
          }}
        >
          <ArrowLeft />
          Новая проверка
        </Button>
        {result.data ? (
          <QuickCheckResult check={result.data} projectId={projectId} />
        ) : result.isError ? (
          <p className="text-sm text-destructive">{describeError(result.error)}</p>
        ) : (
          <Skeleton className="h-64 w-full" />
        )}
      </div>
    );
  }

  if (initial === undefined) {
    return <Skeleton className="h-64 w-full" />;
  }

  return (
    <div className="grid gap-6">
      <QuickCheckForm
        projectId={projectId}
        initial={initial}
        pending={run.isPending}
        onSubmit={(params) => {
          run.mutate(params, {
            onSuccess: (check) => {
              setViewId(check.id);
            },
            onError: (error) => {
              toast.error(describeError(error));
            },
          });
        }}
      />
      {(history.data ?? []).length > 0 && (
        <section className="grid gap-2">
          <h4 className="text-sm font-semibold">Последние разовые проверки</h4>
          <ul className="grid gap-1 text-sm">
            {(history.data ?? []).slice(0, HISTORY_SHOWN).map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  className="flex w-full items-center gap-2 rounded-md px-2 py-1 text-left hover:bg-muted"
                  onClick={() => {
                    setViewId(item.id);
                  }}
                >
                  <EngineIcon engine={item.engine} />
                  <DeviceIcon device={item.device} />
                  <span className="truncate">{item.text}</span>
                  <span className="text-muted-foreground">{item.region_name}</span>
                  <span className="ml-auto font-medium tabular-nums">
                    {item.organic_position ?? "—"}
                  </span>
                  <span className="w-28 text-right text-xs text-muted-foreground">
                    {formatDateTime(item.checked_at)}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
