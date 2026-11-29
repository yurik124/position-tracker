// Общая настройка тестов: очистка DOM и подменённых функций после каждого теста.
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
