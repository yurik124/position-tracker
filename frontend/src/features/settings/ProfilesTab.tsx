// Вкладка «Профили»: профили проверки текущего проекта и конструктор.
import { Trash2, WandSparkles } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useDeleteProfile, useProfiles, useUpdateProfile } from "@/api/projects";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { DeviceIcon, EngineIcon } from "@/components/SearchIcons";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useCurrentProject } from "@/lib/project-context";
import type { ProfileIn, ProfileOut } from "@/types/api";

import { MAX_DEPTH, MIN_DEPTH, ProfileBuilderDialog } from "./ProfileBuilderDialog";

/** Данные профиля для PUT с изменёнными полями. */
function withChanges(profile: ProfileOut, changes: Partial<ProfileIn>): ProfileIn {
  return {
    name: profile.name,
    engine: profile.engine,
    device: profile.device,
    region_id: profile.region_id,
    region_name: profile.region_name,
    depth_pages: profile.depth_pages,
    break_domain: profile.break_domain ?? false,
    is_active: profile.is_active ?? true,
    ...changes,
  };
}

export function ProfilesTab() {
  const { project } = useCurrentProject();
  const profiles = useProfiles(project?.id);
  const update = useUpdateProfile();
  const remove = useDeleteProfile();
  const [builderOpen, setBuilderOpen] = useState(false);
  const [deleting, setDeleting] = useState<ProfileOut | undefined>();

  if (project === undefined) {
    return <p className="text-sm text-muted-foreground">Сначала создайте проект.</p>;
  }

  const change = (profile: ProfileOut, changes: Partial<ProfileIn>) => {
    update.mutate(
      { id: profile.id, data: withChanges(profile, changes) },
      {
        onError: (error) => {
          toast.error(describeError(error));
        },
      },
    );
  };

  const confirmDelete = () => {
    if (deleting === undefined) {
      return;
    }
    remove.mutate(deleting.id, {
      onSuccess: () => {
        toast.success(`Профиль «${deleting.name}» удалён`);
        setDeleting(undefined);
      },
      onError: (error) => {
        toast.error(describeError(error));
      },
    });
  };

  const items = profiles.data ?? [];

  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between">
        <div className="grid gap-1">
          <CardTitle>Профили проверки — {project.name}</CardTitle>
          <CardDescription>
            Поисковая система, устройство, регион и глубина. Запрос проверяется в каждом своём
            профиле.
          </CardDescription>
        </div>
        <Button
          onClick={() => {
            setBuilderOpen(true);
          }}
        >
          <WandSparkles />
          Конструктор профилей
        </Button>
      </CardHeader>
      <CardContent>
        {profiles.isLoading ? (
          <Skeleton className="h-24 w-full" />
        ) : items.length === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            Профилей пока нет. Откройте конструктор и выберите регионы и устройства.
          </p>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Название</TableHead>
                <TableHead>ПС</TableHead>
                <TableHead>Устр.</TableHead>
                <TableHead>Регион</TableHead>
                <TableHead>Глубина, стр.</TableHead>
                <TableHead>Экономный</TableHead>
                <TableHead>Активен</TableHead>
                <TableHead className="text-right">Запросов</TableHead>
                <TableHead />
              </TableRow>
            </TableHeader>
            <TableBody>
              {items.map((profile) => (
                <TableRow key={profile.id}>
                  <TableCell className="font-medium">{profile.name}</TableCell>
                  <TableCell>
                    <EngineIcon engine={profile.engine} />
                  </TableCell>
                  <TableCell>
                    <DeviceIcon device={profile.device} />
                  </TableCell>
                  <TableCell>
                    {profile.region_name}{" "}
                    <span className="text-muted-foreground">({profile.region_id})</span>
                  </TableCell>
                  <TableCell>
                    <DepthInput
                      value={profile.depth_pages}
                      label={`Глубина «${profile.name}»`}
                      onCommit={(depth) => {
                        change(profile, { depth_pages: depth });
                      }}
                    />
                  </TableCell>
                  <TableCell>
                    <Switch
                      aria-label={`Экономный режим «${profile.name}»`}
                      checked={profile.break_domain ?? false}
                      onCheckedChange={(checked) => {
                        change(profile, { break_domain: checked });
                      }}
                    />
                  </TableCell>
                  <TableCell>
                    <Switch
                      aria-label={`Профиль «${profile.name}» активен`}
                      checked={profile.is_active ?? true}
                      onCheckedChange={(checked) => {
                        change(profile, { is_active: checked });
                      }}
                    />
                  </TableCell>
                  <TableCell className="text-right">{profile.queries_count}</TableCell>
                  <TableCell className="text-right">
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Удалить «${profile.name}»`}
                      onClick={() => {
                        setDeleting(profile);
                      }}
                    >
                      <Trash2 />
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </CardContent>
      <ProfileBuilderDialog
        open={builderOpen}
        onOpenChange={setBuilderOpen}
        projectId={project.id}
        existing={items}
      />
      <ConfirmDialog
        open={deleting !== undefined}
        onOpenChange={(open) => {
          if (!open) {
            setDeleting(undefined);
          }
        }}
        title="Удалить профиль?"
        description={
          <>
            Профиль «{deleting?.name}» и история позиций в нём будут удалены. Запросы останутся в
            проекте.
          </>
        }
        confirmLabel="Удалить"
        pending={remove.isPending}
        onConfirm={confirmDelete}
      />
    </Card>
  );
}

/** Глубина профиля: сохраняется при уходе из поля или по Enter. */
function DepthInput({
  value,
  label,
  onCommit,
}: {
  value: number;
  label: string;
  onCommit: (value: number) => void;
}) {
  const [text, setText] = useState(String(value));
  const commit = () => {
    const depth = Number(text);
    if (Number.isInteger(depth) && depth >= MIN_DEPTH && depth <= MAX_DEPTH) {
      if (depth !== value) {
        onCommit(depth);
      }
    } else {
      toast.error(`Глубина — от ${MIN_DEPTH} до ${MAX_DEPTH} страниц`);
      setText(String(value));
    }
  };
  return (
    <Input
      type="number"
      className="h-8 w-20"
      aria-label={label}
      min={MIN_DEPTH}
      max={MAX_DEPTH}
      value={text}
      onChange={(event) => {
        setText(event.target.value);
      }}
      onBlur={commit}
      onKeyDown={(event) => {
        if (event.key === "Enter") {
          commit();
        }
      }}
    />
  );
}
