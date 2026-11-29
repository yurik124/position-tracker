// Вкладка «Проекты»: список, создание, изменение, удаление.
import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useDeleteProject } from "@/api/projects";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useCurrentProject } from "@/lib/project-context";
import type { ProjectOut } from "@/types/api";

import { ProjectDialog } from "./ProjectDialog";

export function ProjectsTab() {
  const { projects, project: current, isLoading } = useCurrentProject();
  const remove = useDeleteProject();
  const [editing, setEditing] = useState<ProjectOut | undefined>();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [deleting, setDeleting] = useState<ProjectOut | undefined>();

  const openDialog = (project?: ProjectOut) => {
    setEditing(project);
    setDialogOpen(true);
  };

  const confirmDelete = () => {
    if (deleting === undefined) {
      return;
    }
    remove.mutate(deleting.id, {
      onSuccess: () => {
        toast.success(`Проект «${deleting.name}» удалён`);
        setDeleting(undefined);
      },
      onError: (error) => {
        toast.error(describeError(error));
      },
    });
  };

  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between">
        <div className="grid gap-1">
          <CardTitle>Проекты</CardTitle>
          <CardDescription>Сайты, позиции которых отслеживаются.</CardDescription>
        </div>
        <Button
          onClick={() => {
            openDialog();
          }}
        >
          <Plus />
          Новый проект
        </Button>
      </CardHeader>
      <CardContent>
        {isLoading ? (
          <Skeleton className="h-24 w-full" />
        ) : projects.length === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            Проектов пока нет. Создайте первый — укажите название и домен сайта.
          </p>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Название</TableHead>
                <TableHead>Домен</TableHead>
                <TableHead>Зеркала</TableHead>
                <TableHead className="text-right">Профилей</TableHead>
                <TableHead className="text-right">Запросов</TableHead>
                <TableHead />
              </TableRow>
            </TableHeader>
            <TableBody>
              {projects.map((project) => (
                <TableRow key={project.id}>
                  <TableCell className="font-medium">
                    {project.name}{" "}
                    {project.id === current?.id && <Badge variant="secondary">текущий</Badge>}
                  </TableCell>
                  <TableCell>{project.domain}</TableCell>
                  <TableCell className="text-muted-foreground">
                    {project.mirrors.length > 0 ? project.mirrors.join(", ") : "—"}
                  </TableCell>
                  <TableCell className="text-right">{project.profiles_count}</TableCell>
                  <TableCell className="text-right">{project.queries_count}</TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Изменить «${project.name}»`}
                      onClick={() => {
                        openDialog(project);
                      }}
                    >
                      <Pencil />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Удалить «${project.name}»`}
                      onClick={() => {
                        setDeleting(project);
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
      <ProjectDialog open={dialogOpen} onOpenChange={setDialogOpen} project={editing} />
      <ConfirmDialog
        open={deleting !== undefined}
        onOpenChange={(open) => {
          if (!open) {
            setDeleting(undefined);
          }
        }}
        title="Удалить проект?"
        description={
          <>
            Проект «{deleting?.name}» будет удалён вместе с профилями, запросами и историей позиций.
            Отменить это нельзя.
          </>
        }
        confirmLabel="Удалить"
        pending={remove.isPending}
        onConfirm={confirmDelete}
      />
    </Card>
  );
}
