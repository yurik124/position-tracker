// Переключатель темы: светлая → тёмная → как в системе.
import { Monitor, Moon, Sun } from "lucide-react";

import { Button } from "@/components/ui/button";

import { useTheme, type Theme } from "./theme-context";

const NEXT_THEME: Record<Theme, Theme> = { light: "dark", dark: "system", system: "light" };
const THEME_LABEL: Record<Theme, string> = {
  light: "Светлая тема",
  dark: "Тёмная тема",
  system: "Тема как в системе",
};

export function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  const Icon = theme === "light" ? Sun : theme === "dark" ? Moon : Monitor;

  return (
    <Button
      variant="ghost"
      size="icon"
      title={`${THEME_LABEL[theme]} (нажмите, чтобы сменить)`}
      aria-label={THEME_LABEL[theme]}
      onClick={() => {
        setTheme(NEXT_THEME[theme]);
      }}
    >
      <Icon />
    </Button>
  );
}
