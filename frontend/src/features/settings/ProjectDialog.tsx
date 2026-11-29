// Создание и изменение проекта.
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useSaveProject } from "@/api/projects";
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
import { Textarea } from "@/components/ui/textarea";
import { useCurrentProject } from "@/lib/project-context";
import type { ProjectOut } from "@/types/api";

interface ProjectDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Проект для изменения; не задан — создание. */
  project?: ProjectOut;
}

export function ProjectDialog({ open, onOpenChange, project }: ProjectDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{project ? "Изменить проект" : "Новый проект"}</DialogTitle>
          <DialogDescription>
            Домен можно ввести как угодно — например, https://www.example.ru/. Программа приведёт
            его к одному виду.
          </DialogDescription>
        </DialogHeader>
        {/* Форма монтируется заново при каждом открытии — поля сбрасываются. */}
        {open && (
          <ProjectForm
            project={project}
            onDone={() => {
              onOpenChange(false);
            }}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

function ProjectForm({ project, onDone }: { project?: ProjectOut; onDone: () => void }) {
  const save = useSaveProject();
  const { selectProject } = useCurrentProject();
  const [name, setName] = useState(project?.name ?? "");
  const [domain, setDomain] = useState(project?.domain ?? "");
  const [mirrors, setMirrors] = useState(project?.mirrors.join("\n") ?? "");
  const [subdomains, setSubdomains] = useState(project?.include_subdomains ?? false);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate(
      {
        id: project?.id,
        data: {
          name,
          domain,
          mirrors: mirrors.split("\n").filter((line) => line.trim() !== ""),
          include_subdomains: subdomains,
        },
      },
      {
        onSuccess: (saved) => {
          toast.success(project ? "Проект сохранён" : `Проект «${saved.name}» создан`);
          if (!project) {
            selectProject(saved.id);
          }
          onDone();
        },
        onError: (error) => {
          toast.error(describeError(error));
        },
      },
    );
  };

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <div className="grid gap-2">
        <Label htmlFor="project-name">Название</Label>
        <Input
          id="project-name"
          value={name}
          required
          maxLength={200}
          onChange={(event) => {
            setName(event.target.value);
          }}
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="project-domain">Домен сайта</Label>
        <Input
          id="project-domain"
          value={domain}
          required
          placeholder="example.ru"
          onChange={(event) => {
            setDomain(event.target.value);
          }}
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="project-mirrors">Зеркала — по одному в строке</Label>
        <Textarea
          id="project-mirrors"
          value={mirrors}
          placeholder="example.com"
          onChange={(event) => {
            setMirrors(event.target.value);
          }}
        />
      </div>
      <Label className="font-normal">
        <Checkbox
          checked={subdomains}
          onCheckedChange={(checked) => {
            setSubdomains(checked === true);
          }}
        />
        Засчитывать поддомены (m.example.ru, shop.example.ru). www засчитывается всегда.
      </Label>
      <DialogFooter>
        <Button type="submit" disabled={save.isPending}>
          {project ? "Сохранить" : "Создать"}
        </Button>
      </DialogFooter>
    </form>
  );
}
