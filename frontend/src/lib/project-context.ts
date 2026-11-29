// Текущий проект: выбирается в шапке, запоминается в браузере.
import { createContext, useContext } from "react";

import type { ProjectOut } from "@/types/api";

export interface ProjectContextValue {
  /** Все проекты (пусто, пока загружаются или если их нет). */
  projects: ProjectOut[];
  /** Проекты загружаются. */
  isLoading: boolean;
  /** Текущий проект; нет проектов — `undefined`. */
  project: ProjectOut | undefined;
  /** Выбрать проект. */
  selectProject: (id: number) => void;
}

export const ProjectContext = createContext<ProjectContextValue | null>(null);

/** Текущий проект и список проектов. Работает только внутри ProjectProvider. */
export function useCurrentProject(): ProjectContextValue {
  const value = useContext(ProjectContext);
  if (value === null) {
    throw new Error("useCurrentProject вызван вне ProjectProvider");
  }
  return value;
}

const STORAGE_KEY = "position-tracker.project-id";

/** Сохранённый выбор проекта (хранилище браузера может быть недоступно). */
export function readStoredProjectId(): number | null {
  try {
    const value = window.localStorage.getItem(STORAGE_KEY);
    return value === null ? null : Number(value);
  } catch {
    return null;
  }
}

/** Запоминает выбранный проект. */
export function storeProjectId(id: number): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, String(id));
  } catch {
    // Не удалось сохранить — выбор действует до перезагрузки страницы.
  }
}
