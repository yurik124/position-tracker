// Итог добавления или импорта: сколько добавлено, обновлено, дублей и замечания по строкам.
import type { QueriesAddResult } from "@/types/api";

export function ResultSummary({ result }: { result: QueriesAddResult }) {
  return (
    <div className="grid gap-3 text-sm">
      <ul className="grid gap-1">
        <li>Добавлено: {result.added}</li>
        {result.updated > 0 && <li>Обновлено: {result.updated}</li>}
        <li>Дублей пропущено: {result.duplicates}</li>
      </ul>
      {result.issues.length > 0 && (
        <div className="grid gap-1">
          <p className="font-medium">Замечания по строкам:</p>
          <ul className="grid max-h-48 gap-1 overflow-y-auto text-muted-foreground">
            {result.issues.map((issue) => (
              <li key={`${issue.row}-${issue.reason}`}>
                Строка {issue.row}
                {issue.text && <> («{issue.text}»)</>}: {issue.reason}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
