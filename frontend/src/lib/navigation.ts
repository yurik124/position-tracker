import {
  Bot,
  FileText,
  GitFork,
  History,
  LayoutDashboard,
  ListOrdered,
  Mail,
  Megaphone,
  Search,
  SearchX,
  Settings,
  Sparkles,
  Stethoscope,
  Target,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";

/** Пункт бокового меню. */
export interface NavItem {
  /** Адрес страницы. */
  path: string;
  /** Название раздела в меню и заголовке. */
  title: string;
  icon: LucideIcon;
  /** Этап разработки, на котором появится раздел (для заглушки). */
  stage: number;
}

/** Разделы интерфейса (раздел 13 инструкции). */
export const NAV_ITEMS: readonly NavItem[] = [
  { path: "/", title: "Обзор", icon: LayoutDashboard, stage: 3 },
  { path: "/queries", title: "Запросы", icon: Search, stage: 3 },
  { path: "/pages", title: "Страницы", icon: FileText, stage: 4 },
  { path: "/serp", title: "Выдача", icon: ListOrdered, stage: 4 },
  { path: "/diagnostics", title: "Диагностика", icon: Stethoscope, stage: 7 },
  { path: "/cannibalization", title: "Каннибализация", icon: GitFork, stage: 8 },
  { path: "/competitors", title: "Конкуренты", icon: Users, stage: 9 },
  { path: "/gaps", title: "Упущенные запросы", icon: SearchX, stage: 9 },
  { path: "/discovery", title: "Новые запросы", icon: Sparkles, stage: 12 },
  { path: "/ai-answers", title: "ИИ-ответы", icon: Bot, stage: 10 },
  { path: "/ads", title: "Реклама", icon: Megaphone, stage: 10 },
  { path: "/goals", title: "Цели", icon: Target, stage: 13 },
  { path: "/history", title: "История", icon: History, stage: 4 },
  { path: "/budget", title: "Бюджет", icon: Wallet, stage: 5 },
  { path: "/reports", title: "Отчёты", icon: Mail, stage: 14 },
  { path: "/settings", title: "Настройки", icon: Settings, stage: 3 },
];
