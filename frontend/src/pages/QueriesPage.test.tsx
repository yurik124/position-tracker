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
    expect(within(row).getByText("(5)")).toBeDefined(); // фактическая позиция
    expect(screen.getByRole("columnheader", { name: /Яндекс.*ПК.*Москва/ })).toBeDefined();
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

  it("импортирует файл с выбранным сопоставлением колонок", async () => {
    const fetchMock = mockApi({
      ...API,
      [`POST ${API_PREFIX}/projects/1/import/preview`]: {
        upload_id: "u1",
        file_name: "запросы.csv",
        file_type: "csv",
        encoding: "utf-8-sig",
        delimiter: ";",
        total_rows: 3,
        width: 2,
        rows: [
          ["Запрос", "Группа"],
          ["купить ноутбук", "Ноутбуки"],
          ["планшет", ""],
        ],
        has_header: true,
        mapping: { query: 0, group: 1 },
      },
      [`POST ${API_PREFIX}/projects/1/import`]: {
        added: 2,
        updated: 0,
        duplicates: 0,
        issues: [],
        total_rows: 2,
      },
    });
    renderWithProviders(<App />, "/queries");
    await screen.findByText("купить ноутбук");

    fireEvent.click(screen.getByRole("button", { name: "Импорт" }));
    const file = new File(["Запрос;Группа\n"], "запросы.csv", { type: "text/csv" });
    fireEvent.change(screen.getByLabelText("Файл"), { target: { files: [file] } });

    expect(await screen.findByText(/строк с данными — 2/)).toBeDefined();
    expect(screen.getByRole("combobox", { name: "Поле колонки «Запрос»" }).textContent).toBe(
      "Запрос",
    );
    fireEvent.click(screen.getByRole("button", { name: "Импортировать" }));

    expect(await screen.findByText("Добавлено: 2")).toBeDefined();
    const post = fetchMock.mock.calls.find(([url]) => url === `${API_PREFIX}/projects/1/import`);
    expect(sentBody(post?.[1])).toEqual({
      upload_id: "u1",
      mapping: { query: 0, group: 1 },
      has_header: true,
      update_existing: false,
      profile_ids: [5],
    });
  });

  it("показывает оценку стоимости и запускает проверку", async () => {
    const run = {
      id: 7,
      project_id: 1,
      run_type: "manual",
      status: "running",
      created_at: "2026-11-29T10:00:00Z",
      started_at: "2026-11-29T10:00:00Z",
      finished_at: null,
      estimate_low: "0.02",
      estimate_high: "0.092",
      actual_cost: "0",
      tasks_total: 2,
      tasks_done: 0,
      tasks_failed: 0,
      error: null,
    };
    const fetchMock = mockApi({
      ...API,
      [`POST ${API_PREFIX}/projects/1/checks/estimate`]: {
        tasks: 2,
        queries: 2,
        profiles: [
          {
            profile_id: 5,
            name: "Яндекс · ПК · Москва",
            queries: 2,
            depth_pages: 3,
            ai: true,
            ads: false,
            cost: { low: "0.02", high: "0.08" },
          },
        ],
        positions: { low: "0.02", high: "0.06" },
        ai_answers: { low: "0", high: "0.02" },
        ads: { low: "0", high: "0" },
        total: { low: "0.02", high: "0.08" },
        balance: "61.76",
        balance_error: null,
        affordable: true,
      },
      [`POST ${API_PREFIX}/projects/1/checks`]: run,
      [`${API_PREFIX}/checks/7`]: run,
    });
    renderWithProviders(<App />, "/queries");
    await screen.findByText("купить ноутбук");

    fireEvent.click(screen.getByRole("button", { name: "Проверить все" }));

    expect(await screen.findByText("Итого")).toBeDefined();
    expect(screen.getByText(/61,76/)).toBeDefined();
    expect(screen.getByText("ИИ-ответы", { selector: "span" })).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Запустить" }));

    const progress = await screen.findByRole("status", { name: "Ход проверки" });
    expect(progress.textContent).toContain("0 из 2");
    const start = fetchMock.mock.calls.find(
      ([url, init]) => url === `${API_PREFIX}/projects/1/checks` && init?.method === "POST",
    );
    expect(sentBody(start?.[1])).toEqual({});
  });

  it("блокирует запуск, если не хватает баланса", async () => {
    mockApi({
      ...API,
      [`POST ${API_PREFIX}/projects/1/checks/estimate`]: {
        tasks: 2,
        queries: 2,
        profiles: [],
        positions: { low: "0.02", high: "0.06" },
        ai_answers: { low: "0", high: "0" },
        ads: { low: "0", high: "0" },
        total: { low: "0.02", high: "0.06" },
        balance: "0.01",
        balance_error: null,
        affordable: false,
      },
    });
    renderWithProviders(<App />, "/queries");
    await screen.findByText("купить ноутбук");

    fireEvent.click(screen.getByRole("button", { name: "Проверить все" }));

    expect(await screen.findByText(/Баланса не хватает/)).toBeDefined();
    expect(screen.getByRole("button", { name: "Запустить" }).hasAttribute("disabled")).toBe(true);
  });

  it("быстрая проверка из строки таблицы: стоимость, результат, выдача", async () => {
    const result = {
      id: 3,
      checked_at: "2026-12-01T10:00:00Z",
      text: "купить ноутбук",
      engine: "yandex",
      device: "desktop",
      region_name: "Москва",
      depth_pages: 3,
      cost: "0.022",
      organic_position: 2,
      actual_position: 5,
      url: "https://example.ru/notebooks/",
      region_id: 213,
      ai: true,
      ads: true,
      pages_paid: 1,
      exhausted: false,
      has_ai_answer: true,
      cited_in_ai: true,
      site_in_ads: false,
      tracked: false,
      cards: [
        {
          actual_position: 1,
          organic_position: 1,
          card_type: "organic",
          url: "https://market.example/",
          domain: "market.example",
          title: "Маркет",
          passage: null,
          name: null,
          is_site: false,
        },
        {
          actual_position: 5,
          organic_position: 2,
          card_type: "organic",
          url: "https://example.ru/notebooks/",
          domain: "example.ru",
          title: "Ноутбуки в нашем магазине",
          passage: null,
          name: null,
          is_site: true,
        },
      ],
      ai_answer: { markdown: "Ответ", sources: [] },
      advertisements: [],
    };
    const fetchMock = mockApi({
      ...API,
      [`POST ${API_PREFIX}/projects/1/quick-checks/estimate`]: {
        cost: { low: "0.01", high: "0.046" },
        balance: "61.76",
        balance_error: null,
        affordable: true,
      },
      [`POST ${API_PREFIX}/projects/1/quick-checks`]: result,
      [`${API_PREFIX}/quick-checks/3`]: result,
    });
    renderWithProviders(<App />, "/queries");
    await screen.findByText("купить ноутбук");

    fireEvent.click(screen.getByRole("button", { name: "Быстрая проверка «купить ноутбук»" }));

    expect(await screen.findByDisplayValue("купить ноутбук")).toBeDefined();
    const submit = await screen.findByRole("button", { name: /Проверить — до 0,046/ });
    fireEvent.click(submit);

    expect(await screen.findByText("Ноутбуки в нашем магазине")).toBeDefined();
    expect(screen.getByText("ваш сайт")).toBeDefined();
    expect(screen.getByRole("button", { name: /Добавить в отслеживание/ })).toBeDefined();
    const run = fetchMock.mock.calls.find(
      ([url, init]) => url === `${API_PREFIX}/projects/1/quick-checks` && init?.method === "POST",
    );
    expect(sentBody(run?.[1])).toMatchObject({
      text: "купить ноутбук",
      engine: "yandex",
      device: "desktop",
      region_id: 213,
      depth_pages: 3,
    });
  });

  it("Ctrl+K открывает быструю проверку", async () => {
    mockApi(API);
    renderWithProviders(<App />, "/queries");
    await screen.findByText("купить ноутбук");

    fireEvent.keyDown(window, { key: "k", ctrlKey: true });

    expect(await screen.findByLabelText("Запрос")).toBeDefined();
  });

  it("предлагает создать проект, если проектов нет", async () => {
    mockApi({ ...API, [`${API_PREFIX}/projects`]: [] });
    renderWithProviders(<App />, "/queries");

    expect(await screen.findByText("Проектов пока нет")).toBeDefined();
  });
});
