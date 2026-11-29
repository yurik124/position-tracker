// Маршруты приложения.
import { Route, Routes } from "react-router";

import { AppLayout } from "@/components/layout/AppLayout";
import { NAV_ITEMS } from "@/lib/navigation";
import { NotFoundPage } from "@/pages/NotFoundPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { PlaceholderPage } from "@/pages/PlaceholderPage";
import { QueriesPage } from "@/pages/QueriesPage";
import { SettingsPage } from "@/pages/SettingsPage";

// Разделы, у которых уже есть свои страницы (остальные — заглушки).
const IMPLEMENTED = new Set(["/", "/queries", "/settings"]);

export function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<OverviewPage />} />
        <Route path="/queries" element={<QueriesPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        {NAV_ITEMS.filter((item) => !IMPLEMENTED.has(item.path)).map((item) => (
          <Route
            key={item.path}
            path={item.path}
            element={<PlaceholderPage title={item.title} stage={item.stage} />}
          />
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
