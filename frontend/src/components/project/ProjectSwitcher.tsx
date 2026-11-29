// Выбор текущего проекта в шапке.
import { FolderPlus } from "lucide-react";
import { Link } from "react-router";

import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useCurrentProject } from "@/lib/project-context";

export function ProjectSwitcher() {
  const { projects, project, isLoading, selectProject } = useCurrentProject();

  if (isLoading) {
    return <Skeleton className="h-9 w-48" />;
  }
  if (project === undefined) {
    return (
      <Button asChild variant="outline" size="sm">
        <Link to="/settings?tab=projects">
          <FolderPlus />
          Создать проект
        </Link>
      </Button>
    );
  }
  return (
    <Select
      value={String(project.id)}
      onValueChange={(value) => {
        selectProject(Number(value));
      }}
    >
      <SelectTrigger className="min-w-48" aria-label="Проект">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {projects.map((item) => (
          <SelectItem key={item.id} value={String(item.id)}>
            {item.name}
            <span className="text-muted-foreground">{item.domain}</span>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
