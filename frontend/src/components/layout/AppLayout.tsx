// Каркас страницы: меню слева, шапка с заголовком раздела, содержимое.
import { Outlet, useLocation } from "react-router";

import { ProjectSwitcher } from "@/components/project/ProjectSwitcher";
import { ThemeToggle } from "@/components/theme/ThemeToggle";
import { CheckProgress } from "@/features/checks/CheckProgress";
import { HelpButton } from "@/features/help/HelpButton";
import { QuickCheckButton } from "@/features/quick-check/QuickCheckButton";
import { QuickCheckProvider } from "@/features/quick-check/QuickCheckProvider";
import { NAV_ITEMS } from "@/lib/navigation";

import { Sidebar } from "./Sidebar";

function useSectionTitle(): string {
  const { pathname } = useLocation();
  const item = NAV_ITEMS.find((nav) =>
    nav.path === "/" ? pathname === "/" : pathname.startsWith(nav.path),
  );
  return item?.title ?? "Страница не найдена";
}

export function AppLayout() {
  const title = useSectionTitle();

  return (
    <QuickCheckProvider>
      <div className="flex h-screen overflow-hidden">
        <Sidebar />
        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-14 shrink-0 items-center justify-between border-b px-6">
            <h1 className="text-lg font-semibold">{title}</h1>
            <div className="flex items-center gap-2">
              <QuickCheckButton />
              <ProjectSwitcher />
              <HelpButton title={title} />
              <ThemeToggle />
            </div>
          </header>
          <main className="flex-1 overflow-y-auto p-6">
            <Outlet />
          </main>
          <CheckProgress />
        </div>
      </div>
    </QuickCheckProvider>
  );
}
