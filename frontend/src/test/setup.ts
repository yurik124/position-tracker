// Общая настройка тестов: очистка DOM и подменённых функций после каждого теста.
import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

// В jsdom нет ResizeObserver, а компоненты Radix (флажок, переключатель) его используют.
class ResizeObserverStub {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
}
globalThis.ResizeObserver ??= ResizeObserverStub;

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
