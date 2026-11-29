import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "@/App";
import { API_PREFIX } from "@/api/client";
import { mockApi, renderWithProviders } from "@/test/utils";

const PROJECT = {
  id: 1,
  name: "Мой сайт",
  domain: "example.ru",
  mirrors: [],
  include_subdomains: false,
  created_at: "2026-11-29T00:00:00Z",
  profiles_count: 1,
  queries_count: 2,
};

const PROFILE = {
  id: 5,
  project_id: 1,
  name: "Яндекс · ПК · Москва",
  engine: "yandex",
  device: "desktop",
  region_id: 213,
  region_name: "Москва",
  depth_pages: 3,
  break_domain: false,
  is_active: true,
  created_at: "2026-11-29T00:00:00Z",
  queries_count: 2,
};

function query(id: number, text: string) {
  return {
    id,
    text,
    group_id: null,
    group_name: id === 10 ? "Ноутбуки" : null,
    priority_id: null,
    priority_name: null,
    target_url: null,
    source: "manual",
    created_at: "2026-11-29T00:00:00Z",
    tags: id === 10 ? [{ id: 1, name: "коммерция" }] : [],
    profile_ids: [5],
  };
}

const POSITION = {
  query_id: 10,
  profile_id: 5,
  checked_at: "2026-11-29T10:00:00Z",
  organic_position: 3,
  actual_position: 5,
  url: "https://example.ru/notebooks/",
  depth_pages: 3,
  has_ai_answer: true,
  cited_in_ai: true,
  site_in_ads: false,
  has_previous: true,
  previous_position: 5,
  change: 2,
};

const LIST_URL = `${API_PREFIX}/projects/1/queries?sort=text&offset=0&limit=100`;

const API = {
  [`${API_PREFIX}/health`]: { status: "ok", database: "ok" },
  [`${API_PREFIX}/version`]: { name: "Позиции", version: "0.3.0" },
  [`${API_PREFIX}/projects`]: [PROJECT],
  [`${API_PREFIX}/projects/1/profiles`]: [PROFILE],
  [`${API_PREFIX}/projects/1/groups`]: [],
  [`${API_PREFIX}/projects/1/tags`]: [],
  [`${API_PREFIX}/priorities`]: [],
  [`${API_PREFIX}/projects/1/positions`]: [POSITION],
  [LIST_URL]: {
    items: [query(10, "купить ноутбук"), query(11, "ноутбук игровой")],
    total: 2,
    offset: 0,
    limit: 100,
  },
};

function sentBody(init: RequestInit | undefined): unknown {
  return JSON.parse(init?.body as string);
}

describe("Запросы", () => {
  it("показывает запросы с позициями по профилям", async () => {
    mockApi(API);
    renderWithProviders(<App />, "/queries");

    const row = (await screen.findByText("купить ноутбук")).closest("tr") as HTMLElement;
    expect(within(row).getByText("Ноутбуки")).toBeDefined();
    expect(within(row).getByText("коммерция")).toBeDefined();
    await waitFor(() => {
      expect(within(row).getByText("3")).toBeDefined();
    });
    expect(within(row).getByText("▲2")).toBeDefined();
    expect(screen.getByRole("columnheader", { name: "Яндекс · ПК · Москва" })).toBeDefined();
    // Второй запрос ещё не проверялся.
    const second = screen.getByText("ноутбук игровой").closest("tr") as HTMLElement;
    expect(within(second).getByTitle("Ещё не проверялся")).toBeDefined();
    expect(screen.getByText("1–2 из 2")).toBeDefined();
  });

  it("выбор строк открывает панель массовых действий", async () => {
    mockApi(API);
    renderWithProviders(<App />, "/queries");

    fireEvent.click(await screen.findByRole("checkbox", { name: "Выбрать «купить ноутбук»" }));

    expect(await screen.findByText("Выбрано: 1")).toBeDefined();
  });

  it("добавляет запросы во все активные профили", async () => {
    const fetchMock = mockApi({
      ...API,
      [`POST ${API_PREFIX}/projects/1/queries`]: {
        added: 2,
        updated: 0,
        duplicates: 0,
        issues: [],
      },
    });
    renderWithProviders(<App />, "/queries");
    await screen.findByText("купить ноутбук");

    fireEvent.click(screen.getByRole("button", { name: "Добавить запросы" }));
    fireEvent.change(screen.getByLabelText("Запросы"), {
      target: { value: "ноутбук\nпланшет\n" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Добавить" }));

    expect(await screen.findByText("Добавлено: 2")).toBeDefined();
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === "POST");
    expect(sentBody(post?.[1])).toMatchObject({
      texts: ["ноутбук", "планшет", ""],
      profile_ids: [5],
      tag_names: [],
    });
  });

  it("предлагает создать проект, если проектов нет", async () => {
    mockApi({ ...API, [`${API_PREFIX}/projects`]: [] });
    renderWithProviders(<App />, "/queries");

    expect(await screen.findByText("Проектов пока нет")).toBeDefined();
  });
});
