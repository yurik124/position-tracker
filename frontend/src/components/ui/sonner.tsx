// Всплывающие уведомления (тосты) в цветах текущей темы.
import { Toaster as Sonner } from "sonner";

import { useTheme } from "@/components/theme/theme-context";

export function Toaster() {
  const { theme } = useTheme();
  return <Sonner theme={theme} position="bottom-right" richColors closeButton />;
}
