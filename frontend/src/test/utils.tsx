// Помощники тестов: отрисовка с провайдерами и подмена ответов API.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, type RenderResult } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";

import { ProjectProvider } from "@/components/project/ProjectProvider";
import { ThemeProvider } from "@/components/theme/ThemeProvider";
import { TooltipProvider } from "@/components/ui/tooltip";

/** Отрисовывает компонент с QueryClient, темой и роутером на адресе `path`. */
export function renderWithProviders(ui: ReactElement, path = "/"): RenderResult {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <TooltipProvider>
          <ProjectProvider>
            <MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter>
          </ProjectProvider>
        </TooltipProvider>
      </ThemeProvider>
    </QueryClientProvider>,
  );
}

/**
 * Подменяет fetch: ответ берётся из словаря, остальное — 404.
 *
 * Ключ — путь (`/api/v1/projects`) для любого метода или «МЕТОД путь»
 * (`POST /api/v1/projects`) для конкретного метода.
 */
export function mockApi(responses: Record<string, unknown>) {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url =
      typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
    const method = init?.method ?? "GET";
    const body = responses[`${method} ${url}`] ?? responses[url];
    return Promise.resolve(
      body === undefined
        ? new Response(JSON.stringify({ detail: "Не найдено" }), { status: 404 })
        : new Response(JSON.stringify(body), { status: 200 }),
    );
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
