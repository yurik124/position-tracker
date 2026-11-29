// Суммы в рублях для показа.
import type { CostRangeOut } from "@/types/api";

const formatter = new Intl.NumberFormat("ru-RU", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 3,
});

/**
 * Сумма в рублях: «1 234,50 ₽», «0,034 ₽».
 *
 * @param amount Сумма из API (Decimal приходит строкой или числом).
 */
export function formatRub(amount: number | string): string {
  return `${formatter.format(Number(amount))} ₽`;
}

/** «0,01 — 0,03 ₽» или «0,02 ₽», если границы совпадают. */
export function formatRange(range: CostRangeOut): string {
  if (Number(range.low) === Number(range.high)) {
    return formatRub(range.high);
  }
  return `${formatRub(range.low).replace(" ₽", "")} — ${formatRub(range.high)}`;
}
