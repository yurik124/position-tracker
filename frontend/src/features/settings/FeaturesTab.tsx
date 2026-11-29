// Вкладка «Модули»: включение и выключение платных и необязательных функций по уровням.
import { useState } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useFeatures, useSetFeature, type FeatureContext } from "@/api/features";
import { useProfiles } from "@/api/projects";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { SCOPE_TITLES, SOURCE_TITLES } from "@/lib/labels";
import { useCurrentProject } from "@/lib/project-context";
import type { FeatureScope, FeatureStateOut } from "@/types/api";

/** Выбранный уровень: глобально, проект или профиль. */
interface Level {
  scope: FeatureScope;
  scopeId: number;
  context: FeatureContext;
}

const GLOBAL_LEVEL = "global";
/** ID глобального уровня в API. */
const GLOBAL_SCOPE_ID = 0;

function parseLevel(value: string, projectId: number | undefined): Level {
  if (value.startsWith("profile:")) {
    const profileId = Number(value.slice("profile:".length));
    return { scope: "profile", scopeId: profileId, context: { profileId } };
  }
  if (value === "project" && projectId !== undefined) {
    return { scope: "project", scopeId: projectId, context: { projectId } };
  }
  return { scope: "global", scopeId: GLOBAL_SCOPE_ID, context: {} };
}

type Choice = "inherit" | "on" | "off";

const CHOICES: { value: Choice; label: string }[] = [
  { value: "inherit", label: "Как у родителя" },
  { value: "on", label: "Вкл." },
  { value: "off", label: "Выкл." },
];

function currentChoice(feature: FeatureStateOut, scope: FeatureScope): Choice {
  const value = feature.values[scope];
  if (value === undefined) {
    return "inherit";
  }
  return value ? "on" : "off";
}

export function FeaturesTab() {
  const { project } = useCurrentProject();
  const profiles = useProfiles(project?.id);
  const [levelValue, setLevelValue] = useState(GLOBAL_LEVEL);
  const level = parseLevel(levelValue, project?.id);
  const features = useFeatures(level.context);
  const setFeature = useSetFeature();

  const choose = (feature: FeatureStateOut, choice: Choice) => {
    setFeature.mutate(
      {
        scope: level.scope,
        scopeId: level.scopeId,
        feature: feature.feature,
        enabled: choice === "inherit" ? null : choice === "on",
      },
      {
        onError: (error) => {
          toast.error(describeError(error));
        },
      },
    );
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Модули</CardTitle>
        <CardDescription>
          Платные и необязательные функции. Значение задаётся на уровне «глобально → проект →
          профиль»: «как у родителя» берёт значение уровнем выше. Выключенный модуль не
          запрашивается и не входит в оценку стоимости; история сохраняется.
        </CardDescription>
        <div className="pt-2">
          <Select value={levelValue} onValueChange={setLevelValue}>
            <SelectTrigger className="min-w-64" aria-label="Уровень">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={GLOBAL_LEVEL}>Глобально — для всех проектов</SelectItem>
              {project && <SelectItem value="project">Проект «{project.name}»</SelectItem>}
              {(profiles.data ?? []).map((profile) => (
                <SelectItem key={profile.id} value={`profile:${profile.id}`}>
                  Профиль «{profile.name}»
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </CardHeader>
      <CardContent>
        {features.isLoading ? (
          <Skeleton className="h-64 w-full" />
        ) : features.isError ? (
          <p className="text-sm text-destructive">{describeError(features.error)}</p>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Модуль</TableHead>
                <TableHead>Стоимость</TableHead>
                <TableHead>{SCOPE_TITLES[level.scope]}</TableHead>
                <TableHead>Итог</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(features.data?.features ?? []).map((feature) => (
                <TableRow key={feature.feature}>
                  <TableCell className="max-w-sm whitespace-normal">
                    <div className="font-medium">{feature.title}</div>
                    <div className="text-xs text-muted-foreground">{feature.description}</div>
                  </TableCell>
                  <TableCell className="text-sm whitespace-normal">{feature.cost}</TableCell>
                  <TableCell>
                    {feature.scopes.includes(level.scope) ? (
                      <div
                        className="inline-flex rounded-md border p-0.5"
                        role="radiogroup"
                        aria-label={`${feature.title}: значение`}
                      >
                        {CHOICES.map((choice) => {
                          const active = currentChoice(feature, level.scope) === choice.value;
                          return (
                            <Button
                              key={choice.value}
                              size="sm"
                              variant={active ? "default" : "ghost"}
                              className="h-7"
                              role="radio"
                              aria-checked={active}
                              disabled={setFeature.isPending}
                              onClick={() => {
                                choose(feature, choice.value);
                              }}
                            >
                              {choice.label}
                            </Button>
                          );
                        })}
                      </div>
                    ) : (
                      <span className="text-xs text-muted-foreground">
                        Настраивается: {feature.scopes.map((s) => SCOPE_TITLES[s]).join(", ")}
                      </span>
                    )}
                  </TableCell>
                  <TableCell>
                    <Badge variant={feature.enabled ? "success" : "outline"}>
                      {feature.enabled ? "Вкл." : "Выкл."}
                    </Badge>
                    <div className="mt-1 text-xs text-muted-foreground">
                      {SOURCE_TITLES[feature.source]}
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
    </Card>
  );
}
