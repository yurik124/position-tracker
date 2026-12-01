// Таблица запросов: выбор строк, атрибуты, позиции по профилям (колонки можно скрывать).
import {
  flexRender,
  getCoreRowModel,
  useReactTable,
  type ColumnDef,
  type OnChangeFn,
  type RowSelectionState,
  type VisibilityState,
} from "@tanstack/react-table";
import { Pencil, Zap } from "lucide-react";
import { useMemo } from "react";

import { ProfileBadge } from "@/components/SearchIcons";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { WithTooltip } from "@/components/ui/tooltip";
import type { ProfileOut, QueryOut } from "@/types/api";

import { PositionCell } from "./PositionCell";
import { positionKey, profileColumnId, type PositionMap } from "./query-utils";

interface QueriesTableProps {
  queries: QueryOut[];
  profiles: readonly ProfileOut[];
  positions: PositionMap;
  rowSelection: RowSelectionState;
  onRowSelectionChange: OnChangeFn<RowSelectionState>;
  columnVisibility: VisibilityState;
  onEdit: (query: QueryOut) => void;
  /** Быстрая проверка запроса (с параметрами его первого профиля). */
  onQuickCheck: (query: QueryOut) => void;
}

export function QueriesTable({
  queries,
  profiles,
  positions,
  rowSelection,
  onRowSelectionChange,
  columnVisibility,
  onEdit,
  onQuickCheck,
}: QueriesTableProps) {
  const columns = useMemo<ColumnDef<QueryOut>[]>(
    () => [
      {
        id: "select",
        header: ({ table }) => (
          <Checkbox
            aria-label="Выбрать все на странице"
            checked={
              table.getIsAllPageRowsSelected()
                ? true
                : table.getIsSomePageRowsSelected()
                  ? "indeterminate"
                  : false
            }
            onCheckedChange={(checked) => {
              table.toggleAllPageRowsSelected(checked === true);
            }}
          />
        ),
        cell: ({ row }) => (
          <Checkbox
            aria-label={`Выбрать «${row.original.text}»`}
            checked={row.getIsSelected()}
            onCheckedChange={(checked) => {
              row.toggleSelected(checked === true);
            }}
          />
        ),
      },
      {
        id: "text",
        header: "Запрос",
        cell: ({ row }) => <QueryTextCell query={row.original} />,
      },
      {
        id: "group",
        header: "Группа",
        cell: ({ row }) =>
          row.original.group_name ?? <span className="text-muted-foreground">—</span>,
      },
      {
        id: "priority",
        header: "Приоритет",
        cell: ({ row }) =>
          row.original.priority_name ?? <span className="text-muted-foreground">—</span>,
      },
      ...profiles.map<ColumnDef<QueryOut>>((profile) => ({
        id: profileColumnId(profile.id),
        header: () => (
          <ProfileBadge
            engine={profile.engine}
            device={profile.device}
            regionName={profile.region_name}
            name={profile.name}
          />
        ),
        cell: ({ row }) =>
          row.original.profile_ids.includes(profile.id) ? (
            <PositionCell position={positions.get(positionKey(row.original.id, profile.id))} />
          ) : (
            <span className="text-muted-foreground" title="Запрос не проверяется в профиле">
              —
            </span>
          ),
      })),
      {
        id: "actions",
        header: "",
        cell: ({ row }) => (
          <span className="inline-flex whitespace-nowrap">
            <WithTooltip content="Быстрая проверка">
              <Button
                variant="ghost"
                size="icon"
                className="size-7"
                aria-label={`Быстрая проверка «${row.original.text}»`}
                onClick={() => {
                  onQuickCheck(row.original);
                }}
              >
                <Zap />
              </Button>
            </WithTooltip>
            <WithTooltip content="Изменить запрос">
              <Button
                variant="ghost"
                size="icon"
                className="size-7"
                aria-label={`Изменить «${row.original.text}»`}
                onClick={() => {
                  onEdit(row.original);
                }}
              >
                <Pencil />
              </Button>
            </WithTooltip>
          </span>
        ),
      },
    ],
    [profiles, positions, onEdit, onQuickCheck],
  );

  const table = useReactTable({
    data: queries,
    columns,
    getRowId: (row) => String(row.id),
    getCoreRowModel: getCoreRowModel(),
    state: { rowSelection, columnVisibility },
    onRowSelectionChange,
    enableRowSelection: true,
  });

  return (
    <Table>
      <TableHeader>
        {table.getHeaderGroups().map((group) => (
          <TableRow key={group.id}>
            {group.headers.map((header) => (
              <TableHead key={header.id}>
                {header.isPlaceholder
                  ? null
                  : flexRender(header.column.columnDef.header, header.getContext())}
              </TableHead>
            ))}
          </TableRow>
        ))}
      </TableHeader>
      <TableBody>
        {table.getRowModel().rows.map((row) => (
          <TableRow key={row.id} data-state={row.getIsSelected() ? "selected" : undefined}>
            {row.getVisibleCells().map((cell) => (
              <TableCell key={cell.id}>
                {flexRender(cell.column.columnDef.cell, cell.getContext())}
              </TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

function QueryTextCell({ query }: { query: QueryOut }) {
  return (
    <div className="grid max-w-md gap-1">
      <span className="font-medium">{query.text}</span>
      {query.target_url && (
        <span className="truncate text-xs text-muted-foreground" title={query.target_url}>
          {query.target_url}
        </span>
      )}
      {query.tags.length > 0 && (
        <span className="flex flex-wrap gap-1">
          {query.tags.map((tag) => (
            <Badge key={tag.id} variant="secondary">
              {tag.name}
            </Badge>
          ))}
        </span>
      )}
    </div>
  );
}
