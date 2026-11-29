// Суммы в рублях для показа.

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
