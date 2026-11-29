// Контекст темы оформления: светлая, тёмная или как в системе.
import { createContext, useContext } from "react";

export type Theme = "light" | "dark" | "system";

export interface ThemeContextValue {
  /** Выбранная пользователем тема. */
  theme: Theme;
  /** Фактическая тема после учёта системной настройки. */
  resolvedTheme: "light" | "dark";
  setTheme: (theme: Theme) => void;
}

export const ThemeContext = createContext<ThemeContextValue | null>(null);

/** Текущая тема и функция её смены. Работает только внутри ThemeProvider. */
export function useTheme(): ThemeContextValue {
  const value = useContext(ThemeContext);
  if (value === null) {
    throw new Error("useTheme вызван вне ThemeProvider");
  }
  return value;
}
