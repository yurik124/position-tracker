// Поставщик текущего проекта: список с сервера + выбор, запомненный в браузере.
import { useCallback, useMemo, useState, type ReactNode } from "react";

import { useProjects } from "@/api/projects";
import {
  ProjectContext,
  readStoredProjectId,
  storeProjectId,
  type ProjectContextValue,
} from "@/lib/project-context";

export function ProjectProvider({ children }: { children: ReactNode }) {
  const projectsQuery = useProjects();
  const [selectedId, setSelectedId] = useState<number | null>(readStoredProjectId);

  const selectProject = useCallback((id: number) => {
    setSelectedId(id);
    storeProjectId(id);
  }, []);

  const value = useMemo<ProjectContextValue>(() => {
    const projects = projectsQuery.data ?? [];
    // Сохранённого проекта нет (удалён, первый запуск) — берём первый по списку.
    const project = projects.find((item) => item.id === selectedId) ?? projects[0];
    return { projects, isLoading: projectsQuery.isLoading, project, selectProject };
  }, [projectsQuery.data, projectsQuery.isLoading, selectedId, selectProject]);

  return <ProjectContext.Provider value={value}>{children}</ProjectContext.Provider>;
}
