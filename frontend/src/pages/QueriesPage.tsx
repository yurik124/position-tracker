// Раздел «Запросы»: таблица с позициями по профилям, фильтры, добавление, массовые действия.
import type { RowSelectionState, VisibilityState } from "@tanstack/react-table";
import { ChevronLeft, ChevronRight, Columns3, FileUp, ListPlus, Play, Search } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router";

import { isActive, useCurrentRun } from "@/api/checks";
import { describeError } from "@/api/client";
import { useProfiles } from "@/api/projects";
import {
  useGroups,
  useLatestPositions,
  usePriorities,
  useQueryList,
  useTags,
  type QueryFilters,
} from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { CheckDialog } from "@/features/checks/CheckDialog";
import { LastRunNotice } from "@/features/checks/LastRunNotice";
import { AddQueriesDialog } from "@/features/queries/AddQueriesDialog";
import { BULK_TITLES, BulkActionDialog } from "@/features/queries/BulkActionDialog";
import { EditQueryDialog } from "@/features/queries/EditQueryDialog";
import { ALL, FilterSelect } from "@/features/queries/FilterSelect";
import { ImportDialog } from "@/features/queries/ImportDialog";
import { QueriesTable } from "@/features/queries/QueriesTable";
import { buildPositionMap, profileColumnId } from "@/features/queries/query-utils";
import { useCurrentProject } from "@/lib/project-context";
import { useOpenQuickCheck } from "@/lib/quick-check-context";
import type { BulkAction, QueryOut, QuerySort } from "@/types/api";

/** Запросов на странице таблицы. */
const PAGE_SIZE = 100;
/** Пауза после ввода в поиске, мс. */
const SEARCH_DELAY_MS = 300;
/** Значение фильтра группы «без группы». */
const NO_GROUP = "none";

const SORT_OPTIONS: { value: QuerySort; label: string }[] = [
  { value: "text", label: "По алфавиту" },
  { value: "-text", label: "По алфавиту (я → а)" },
  { value: "-created_at", label: "Сначала новые" },
  { value: "created_at", label: "Сначала старые" },
];

const BULK_ACTIONS: BulkAction[] = [
  "set_group",
  "add_tags",
  "remove_tags",
  "set_profiles",
  "set_priority",
  "delete",
];

export function QueriesPage() {
  const { project, isLoading } = useCurrentProject();
  if (isLoading) {
    return <Skeleton className="h-64 w-full" />;
  }
  if (project === undefined) {
    return (
      <div className="flex flex-col items-center gap-3 py-24 text-center">
        <p className="text-lg font-medium">Проектов пока нет</p>
        <Button asChild>
          <Link to="/settings?tab=projects">Создать проект</Link>
        </Button>
      </div>
    );
  }
  // Смена проекта сбрасывает фильтры, выбор и страницу.
  return <ProjectQueries key={project.id} projectId={project.id} />;
}

function useDebounced(value: string, delayMs: number): string {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebounced(value);
    }, delayMs);
    return () => {
      window.clearTimeout(timer);
    };
  }, [value, delayMs]);
  return debounced;
}

function optionalNumber(value: string): number | undefined {
  return value === ALL ? undefined : Number(value);
}

function ProjectQueries({ projectId }: { projectId: number }) {
  const profiles = useProfiles(projectId);
  const groups = useGroups(projectId);
  const tags = useTags(projectId);
  const priorities = usePriorities();
  const positions = useLatestPositions(projectId);

  const [searchText, setSearchText] = useState("");
  const search = useDebounced(searchText, SEARCH_DELAY_MS);
  const [group, setGroup] = useState(ALL);
  const [tag, setTag] = useState(ALL);
  const [profile, setProfile] = useState(ALL);
  const [priority, setPriority] = useState(ALL);
  const [sort, setSort] = useState<QuerySort>("text");
  const [offset, setOffset] = useState(0);
  const [rowSelection, setRowSelection] = useState<RowSelectionState>({});
  const [columnVisibility, setColumnVisibility] = useState<VisibilityState>({});
  const [addOpen, setAddOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [checkOpen, setCheckOpen] = useState(false);
  const currentRun = useCurrentRun();
  const [editing, setEditing] = useState<QueryOut | undefined>();
  const [bulkAction, setBulkAction] = useState<BulkAction | undefined>();

  const filters: QueryFilters = {
    search,
    groupId: group === ALL || group === NO_GROUP ? undefined : Number(group),
    noGroup: group === NO_GROUP,
    tagId: optionalNumber(tag),
    profileId: optionalNumber(profile),
    priorityId: optionalNumber(priority),
    sort,
    offset,
    limit: PAGE_SIZE,
  };
  const list = useQueryList(projectId, filters);
  const positionMap = useMemo(() => buildPositionMap(positions.data ?? []), [positions.data]);
  const selectedIds = Object.keys(rowSelection)
    .filter((id) => rowSelection[id])
    .map(Number);
  const hasFilters =
    search.trim() !== "" || [group, tag, profile, priority].some((value) => value !== ALL);

  /** Смена фильтра: первая страница, выбор снимается. */
  const withReset = useCallback(
    (setter: (value: string) => void) => (value: string) => {
      setter(value);
      setOffset(0);
      setRowSelection({});
    },
    [],
  );
  const onEdit = useCallback((query: QueryOut) => {
    setEditing(query);
  }, []);
  const openQuickCheck = useOpenQuickCheck();
  const profileList = useMemo(() => profiles.data ?? [], [profiles.data]);
  const onQuickCheck = useCallback(
    (query: QueryOut) => {
      // Параметры — первого профиля запроса (или без профиля — по умолчанию окна).
      const profile = profileList.find((item) => query.profile_ids.includes(item.id));
      openQuickCheck({
        text: query.text,
        ...(profile && {
          engine: profile.engine,
          device: profile.device,
          regionId: profile.region_id,
          regionName: profile.region_name,
          depthPages: profile.depth_pages,
        }),
      });
    },
    [openQuickCheck, profileList],
  );

  const total = list.data?.total ?? 0;
  const items = list.data?.items ?? [];

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative">
          <Search className="absolute top-2 left-2 size-4 text-muted-foreground" />
          <Input
            className="h-8 w-64 pl-8"
            placeholder="Поиск по запросам"
            aria-label="Поиск по запросам"
            value={searchText}
            onChange={(event) => {
              setSearchText(event.target.value);
              setOffset(0);
              setRowSelection({});
            }}
          />
        </div>
        <FilterSelect
          label="Группа"
          allLabel="Все группы"
          value={group}
          onChange={withReset(setGroup)}
          options={[
            { value: NO_GROUP, label: "Без группы" },
            ...(groups.data ?? []).map((item) => ({
              value: String(item.id),
              label: item.name,
              hint: String(item.queries_count),
            })),
          ]}
        />
        <FilterSelect
          label="Тег"
          allLabel="Все теги"
          value={tag}
          onChange={withReset(setTag)}
          options={(tags.data ?? []).map((item) => ({
            value: String(item.id),
            label: item.name,
            hint: String(item.queries_count),
          }))}
        />
        <FilterSelect
          label="Профиль"
          allLabel="Все профили"
          value={profile}
          onChange={withReset(setProfile)}
          options={profileList.map((item) => ({ value: String(item.id), label: item.name }))}
        />
        <FilterSelect
          label="Приоритет"
          allLabel="Любой приоритет"
          value={priority}
          onChange={withReset(setPriority)}
          options={(priorities.data ?? []).map((item) => ({
            value: String(item.id),
            label: item.name,
          }))}
        />
        <FilterSelect
          label="Сортировка"
          allLabel="По алфавиту"
          value={sort === "text" ? ALL : sort}
          onChange={withReset((value) => {
            setSort(value === ALL ? "text" : (value as QuerySort));
          })}
          options={SORT_OPTIONS.filter((option) => option.value !== "text")}
        />
        <div className="ml-auto flex items-center gap-2">
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="outline" size="sm">
                <Columns3 />
                Колонки
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuLabel>Позиции по профилям</DropdownMenuLabel>
              {profileList.map((item) => {
                const id = profileColumnId(item.id);
                return (
                  <DropdownMenuCheckboxItem
                    key={id}
                    checked={columnVisibility[id] !== false}
                    onCheckedChange={(checked) => {
                      setColumnVisibility({ ...columnVisibility, [id]: checked });
                    }}
                    onSelect={(event) => {
                      event.preventDefault();
                    }}
                  >
                    {item.name}
                  </DropdownMenuCheckboxItem>
                );
              })}
            </DropdownMenuContent>
          </DropdownMenu>
          <Button
            variant="secondary"
            size="sm"
            disabled={isActive(currentRun.data)}
            title={isActive(currentRun.data) ? "Идёт проверка" : undefined}
            onClick={() => {
              setCheckOpen(true);
            }}
          >
            <Play />
            {selectedIds.length > 0
              ? `Проверить выбранные (${selectedIds.length})`
              : "Проверить все"}
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setImportOpen(true);
            }}
          >
            <FileUp />
            Импорт
          </Button>
          <Button
            size="sm"
            onClick={() => {
              setAddOpen(true);
            }}
          >
            <ListPlus />
            Добавить запросы
          </Button>
        </div>
      </div>

      <LastRunNotice projectId={projectId} />

      {/* Полоса выбора всегда занимает место — таблица не прыгает при отметке строк. */}
      <div className="flex h-10 items-center gap-3 rounded-md border bg-muted/50 px-3 text-sm">
        {selectedIds.length > 0 ? (
          <>
            <span>Выбрано: {selectedIds.length}</span>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline" size="sm" className="h-7">
                  Действия
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent>
                {BULK_ACTIONS.map((action) => (
                  <DropdownMenuItem
                    key={action}
                    className={action === "delete" ? "text-destructive" : undefined}
                    onSelect={() => {
                      setBulkAction(action);
                    }}
                  >
                    {BULK_TITLES[action]}
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
            <Button
              variant="ghost"
              size="sm"
              className="h-7"
              onClick={() => {
                setRowSelection({});
              }}
            >
              Снять выбор
            </Button>
          </>
        ) : (
          <span className="text-muted-foreground">
            Отметьте запросы, чтобы изменить их группой или проверить только их.
          </span>
        )}
      </div>

      <Card className="py-2">
        <CardContent className="px-2">
          {list.isLoading ? (
            <Skeleton className="h-64 w-full" />
          ) : list.isError ? (
            <p className="p-4 text-sm text-destructive">{describeError(list.error)}</p>
          ) : items.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-16 text-center">
              <p className="font-medium">
                {hasFilters ? "Ничего не найдено" : "Запросов пока нет"}
              </p>
              {!hasFilters && (
                <Button
                  onClick={() => {
                    setAddOpen(true);
                  }}
                >
                  <ListPlus />
                  Добавить запросы
                </Button>
              )}
            </div>
          ) : (
            <QueriesTable
              queries={items}
              profiles={profileList}
              positions={positionMap}
              rowSelection={rowSelection}
              onRowSelectionChange={setRowSelection}
              columnVisibility={columnVisibility}
              onEdit={onEdit}
              onQuickCheck={onQuickCheck}
            />
          )}
        </CardContent>
      </Card>

      {total > 0 && (
        <div className="flex flex-wrap items-center justify-end gap-2 text-sm text-muted-foreground">
          <span className="mr-auto text-xs">
            Позиция — среди органики, в скобках — фактическая (с рекламой, ИИ-ответом и
            колдунщиками); ▲▼ — изменение к прошлой проверке; наведите на позицию — подробности.
          </span>
          <span>
            {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} из {total}
          </span>
          <Button
            variant="outline"
            size="icon"
            className="size-8"
            aria-label="Предыдущая страница"
            disabled={offset === 0}
            onClick={() => {
              setOffset(Math.max(0, offset - PAGE_SIZE));
              setRowSelection({});
            }}
          >
            <ChevronLeft />
          </Button>
          <Button
            variant="outline"
            size="icon"
            className="size-8"
            aria-label="Следующая страница"
            disabled={offset + PAGE_SIZE >= total}
            onClick={() => {
              setOffset(offset + PAGE_SIZE);
              setRowSelection({});
            }}
          >
            <ChevronRight />
          </Button>
        </div>
      )}

      <AddQueriesDialog
        open={addOpen}
        onOpenChange={setAddOpen}
        projectId={projectId}
        profiles={profileList}
      />
      <CheckDialog
        open={checkOpen}
        onOpenChange={setCheckOpen}
        projectId={projectId}
        target={selectedIds.length > 0 ? { query_ids: selectedIds } : {}}
        scopeLabel={
          selectedIds.length > 0
            ? `выбранные запросы (${selectedIds.length})`
            : "все запросы проекта в активных профилях"
        }
      />
      <ImportDialog
        open={importOpen}
        onOpenChange={setImportOpen}
        projectId={projectId}
        profiles={profileList}
      />
      <EditQueryDialog
        query={editing}
        onClose={() => {
          setEditing(undefined);
        }}
        projectId={projectId}
        profiles={profileList}
      />
      <BulkActionDialog
        action={bulkAction}
        onClose={() => {
          setBulkAction(undefined);
        }}
        projectId={projectId}
        queryIds={selectedIds}
        profiles={profileList}
        onDone={() => {
          setRowSelection({});
        }}
      />
    </div>
  );
}
