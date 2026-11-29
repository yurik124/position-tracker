import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "@/App";
import { API_PREFIX } from "@/api/client";
import { NAV_ITEMS } from "@/lib/navigation";
import { mockApi, renderWithProviders } from "@/test/utils";

const API_OK = {
  [`${API_PREFIX}/health`]: { status: "ok", database: "ok" },
  [`${API_PREFIX}/version`]: { name: "Позиции", version: "0.1.0" },
  [`${API_PREFIX}/projects`]: [],
};

describe("App", () => {
  it("показывает все разделы в меню", () => {
    mockApi(API_OK);
    renderWithProviders(<App />);

    const nav = screen.getByRole("navigation", { name: "Разделы" });
    for (const item of NAV_ITEMS) {
      expect(nav.textContent).toContain(item.title);
    }
  });

  it("на обзоре показывает версию и состояние сервера", async () => {
    mockApi(API_OK);
    renderWithProviders(<App />);

    expect(await screen.findByText("Версия 0.1.0")).toBeDefined();
    expect(await screen.findAllByText("работает")).toHaveLength(2);
  });

  it("сообщает, если сервер не отвечает", async () => {
    mockApi({});
    renderWithProviders(<App />);

    expect(await screen.findByText(/Сервер не отвечает/)).toBeDefined();
  });

  it("показывает заглушку для раздела в разработке", () => {
    mockApi(API_OK);
    renderWithProviders(<App />, "/queries");

    expect(screen.getByText("Раздел «Запросы» в разработке")).toBeDefined();
  });

  it("показывает страницу «не найдено» для неизвестного адреса", () => {
    mockApi(API_OK);
    renderWithProviders(<App />, "/no-such-page");

    expect(screen.getByText("Такой страницы нет")).toBeDefined();
  });
});
