import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "@/App";
import { API_PREFIX } from "@/api/client";
import { mockApi, renderWithProviders } from "@/test/utils";

/** Тело JSON, отправленное в подменённый fetch. */
function sentBody(init: RequestInit | undefined): unknown {
  return JSON.parse(init?.body as string);
}

const PROJECT = {
  id: 1,
  name: "Мой сайт",
  domain: "example.ru",
  mirrors: ["example.com"],
  include_subdomains: false,
  created_at: "2026-11-29T00:00:00Z",
  profiles_count: 2,
  queries_count: 15,
};

const BASE = {
  [`${API_PREFIX}/health`]: { status: "ok", database: "ok" },
  [`${API_PREFIX}/version`]: { name: "Позиции", version: "0.3.0" },
  [`${API_PREFIX}/projects`]: [PROJECT],
  [`${API_PREFIX}/projects/1/profiles`]: [],
};

const FEATURES = {
  project_id: null,
  profile_id: null,
  features: [
    {
      feature: "ads",
      title: "Реклама",
      description: "Рекламодатели и объявления в выдаче",
      cost: "+0,002 ₽ за страницу с рекламой",
      default: true,
      scopes: ["global", "project", "profile"],
      enabled: true,
      source: "default",
      values: {},
    },
    {
      feature: "mcp_server",
      title: "MCP-сервер",
      description: "Доступ Claude к данным программы",
      cost: "бесплатно",
      default: false,
      scopes: ["global"],
      enabled: false,
      source: "default",
      values: {},
    },
  ],
};

describe("Настройки", () => {
  it("показывает проекты со счётчиками и выбранный проект в шапке", async () => {
    mockApi(BASE);
    renderWithProviders(<App />, "/settings");

    const row = (await screen.findByText("example.com")).closest("tr");
    expect(row).not.toBeNull();
    expect(within(row as HTMLElement).getByText("15")).toBeDefined();
    expect(within(row as HTMLElement).getByText("текущий")).toBeDefined();
    expect(screen.getByRole("combobox", { name: "Проект" }).textContent).toContain("Мой сайт");
  });

  it("создаёт проект", async () => {
    const created = { ...PROJECT, id: 2, name: "Новый", domain: "new.ru", mirrors: [] };
    const fetchMock = mockApi({ ...BASE, [`POST ${API_PREFIX}/projects`]: created });
    renderWithProviders(<App />, "/settings");

    fireEvent.click(await screen.findByRole("button", { name: /Новый проект/ }));
    fireEvent.change(screen.getByLabelText("Название"), { target: { value: "Новый" } });
    fireEvent.change(screen.getByLabelText("Домен сайта"), {
      target: { value: "https://www.new.ru/" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Создать" }));

    await waitFor(() => {
      const post = fetchMock.mock.calls.find(([, init]) => init?.method === "POST");
      expect(post).toBeDefined();
      expect(sentBody(post?.[1])).toEqual({
        name: "Новый",
        domain: "https://www.new.ru/",
        mirrors: [],
        include_subdomains: false,
      });
    });
  });

  it("предлагает создать проект, если проектов нет", async () => {
    mockApi({ ...BASE, [`${API_PREFIX}/projects`]: [] });
    renderWithProviders(<App />, "/settings?tab=profiles");

    expect(await screen.findByRole("link", { name: /Создать проект/ })).toBeDefined();
    expect(screen.getByText("Сначала создайте проект.")).toBeDefined();
  });

  it("модули: показывает итог и меняет значение на уровне", async () => {
    const fetchMock = mockApi({
      ...BASE,
      [`${API_PREFIX}/features`]: FEATURES,
      [`PUT ${API_PREFIX}/features/global/0/ads`]: FEATURES,
    });
    renderWithProviders(<App />, "/settings?tab=features");

    // «Реклама» есть и в меню — ждём таблицу модулей по подписи источника.
    expect(await screen.findAllByText("по умолчанию")).toHaveLength(2);
    // MCP-сервер настраивается только глобально — на глобальном уровне есть переключатель.
    expect(screen.getAllByRole("radiogroup")).toHaveLength(2);

    const ads = screen.getByRole("radiogroup", { name: "Реклама: значение" });
    fireEvent.click(within(ads).getByRole("radio", { name: "Выкл." }));

    await waitFor(() => {
      const put = fetchMock.mock.calls.find(([, init]) => init?.method === "PUT");
      expect(put?.[0]).toBe(`${API_PREFIX}/features/global/0/ads`);
      expect(sentBody(put?.[1])).toEqual({ enabled: false });
    });
  });

  it("ключ API: сообщает, что ключ не задан", async () => {
    mockApi({
      ...BASE,
      [`${API_PREFIX}/settings/jsonseo-key`]: { configured: false, source: null, masked: null },
    });
    renderWithProviders(<App />, "/settings?tab=api-key");

    expect(await screen.findByText(/Ключ не задан/)).toBeDefined();
  });
});
