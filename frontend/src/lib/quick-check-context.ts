// Быстрая проверка открывается из любого места: шапка, Ctrl+K, строка таблицы.
import { createContext, useContext } from "react";

import type { Device, SearchEngine } from "@/types/api";

/** Что подставить в форму быстрой проверки. */
export interface QuickCheckPrefill {
  text?: string;
  engine?: SearchEngine;
  device?: Device;
  regionId?: number;
  regionName?: string;
  depthPages?: number;
}

export const QuickCheckContext = createContext<((prefill?: QuickCheckPrefill) => void) | null>(
  null,
);

/** Открыть окно быстрой проверки. Работает внутри QuickCheckProvider. */
export function useOpenQuickCheck(): (prefill?: QuickCheckPrefill) => void {
  const open = useContext(QuickCheckContext);
  if (open === null) {
    throw new Error("useOpenQuickCheck вызван вне QuickCheckProvider");
  }
  return open;
}
