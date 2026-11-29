// Импорт запросов из CSV или XLSX: файл → предпросмотр и выбор колонок → отчёт.
import { FileUp } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { usePreviewImport, useRunImport } from "@/api/imports";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { ImportField, ImportPreview, ImportResult, ProfileOut } from "@/types/api";

import { ProfilesField } from "./fields";
import {
  assignColumn,
  columnNames,
  fieldOfColumn,
  IMPORT_FIELD_TITLES,
  IMPORT_FIELDS,
  mappingPayload,
  type ImportMapping,
} from "./import-mapping";
import { activeProfileIds } from "./query-utils";
import { ResultSummary } from "./ResultSummary";

/** Значение «не импортировать» в выборе поля колонки. */
const SKIP = "skip";
/** Сколько строк данных показывать в предпросмотре. */
const PREVIEW_ROWS = 10;
const ACCEPT = ".csv,.tsv,.txt,.xlsx,.xlsm";

interface ImportDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  projectId: number;
  profiles: readonly ProfileOut[];
}

export function ImportDialog({ open, onOpenChange, projectId, profiles }: ImportDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-4xl">
        <DialogHeader>
          <DialogTitle>Импорт запросов из файла</DialogTitle>
          <DialogDescription>
            CSV (UTF-8 или Windows-1251, разделитель «;», «,» или табуляция), XLSX (первый лист) или
            TXT — один запрос в строке.
          </DialogDescription>
        </DialogHeader>
        {open && (
          <ImportFlow
            projectId={projectId}
            profiles={profiles}
            onDone={() => {
              onOpenChange(false);
            }}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

function ImportFlow({
  projectId,
  profiles,
  onDone,
}: {
  projectId: number;
  profiles: readonly ProfileOut[];
  onDone: () => void;
}) {
  const upload = usePreviewImport(projectId);
  const [preview, setPreview] = useState<ImportPreview | undefined>();
  const [result, setResult] = useState<ImportResult | undefined>();

  if (result) {
    return (
      <div className="grid gap-4">
        <p className="text-sm">Строк с данными в файле: {result.total_rows}</p>
        <ResultSummary result={result} />
        <DialogFooter>
          <Button onClick={onDone}>Готово</Button>
        </DialogFooter>
      </div>
    );
  }
  if (preview) {
    return (
      <MappingStep
        preview={preview}
        projectId={projectId}
        profiles={profiles}
        onBack={() => {
          setPreview(undefined);
        }}
        onImported={setResult}
      />
    );
  }
  return (
    <div className="grid gap-3">
      <Label htmlFor="import-file">Файл</Label>
      <Input
        id="import-file"
        type="file"
        accept={ACCEPT}
        disabled={upload.isPending}
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) {
            upload.mutate(file, {
              onSuccess: setPreview,
              onError: (error) => {
                toast.error(describeError(error));
              },
            });
          }
        }}
      />
      {upload.isPending && (
        <p className="flex items-center gap-2 text-sm text-muted-foreground">
          <FileUp className="size-4" />
          Читаю файл…
        </p>
      )}
    </div>
  );
}

function MappingStep({
  preview,
  projectId,
  profiles,
  onBack,
  onImported,
}: {
  preview: ImportPreview;
  projectId: number;
  profiles: readonly ProfileOut[];
  onBack: () => void;
  onImported: (result: ImportResult) => void;
}) {
  const run = useRunImport(projectId);
  const [hasHeader, setHasHeader] = useState(preview.has_header);
  const [mapping, setMapping] = useState<ImportMapping>(preview.mapping);
  const [updateExisting, setUpdateExisting] = useState(false);
  const [profileIds, setProfileIds] = useState(() => activeProfileIds(profiles));

  const names = columnNames(preview.rows, preview.width, hasHeader);
  const dataRows = preview.rows.slice(hasHeader ? 1 : 0, (hasHeader ? 1 : 0) + PREVIEW_ROWS);
  const dataTotal = preview.total_rows - (hasHeader ? 1 : 0);

  const submit = () => {
    run.mutate(
      {
        upload_id: preview.upload_id,
        mapping: mappingPayload(mapping),
        has_header: hasHeader,
        update_existing: updateExisting,
        profile_ids: profileIds,
      },
      {
        onSuccess: (result) => {
          toast.success(`Импортировано запросов: ${result.added}`);
          onImported(result);
        },
        onError: (error) => {
          toast.error(describeError(error));
        },
      },
    );
  };

  return (
    <div className="grid gap-4">
      <p className="text-sm text-muted-foreground">
        «{preview.file_name}»: строк с данными — {dataTotal}
        {preview.encoding && `, кодировка ${preview.encoding}`}. Выберите, что лежит в каждой
        колонке.
      </p>
      <Label className="font-normal">
        <Checkbox
          checked={hasHeader}
          onCheckedChange={(checked) => {
            setHasHeader(checked === true);
          }}
        />
        Первая строка — заголовки (не импортируется)
      </Label>
      <div className="max-h-80 overflow-auto rounded-md border">
        <Table>
          <TableHeader>
            <TableRow>
              {names.map((name, column) => (
                <TableHead key={column} className="min-w-40 align-top">
                  <div className="grid gap-1 py-1">
                    <span className="truncate" title={name}>
                      {name}
                    </span>
                    <Select
                      value={fieldOfColumn(mapping, column) ?? SKIP}
                      onValueChange={(value) => {
                        setMapping(
                          assignColumn(
                            mapping,
                            column,
                            value === SKIP ? undefined : (value as ImportField),
                          ),
                        );
                      }}
                    >
                      <SelectTrigger className="h-8 w-full" aria-label={`Поле колонки «${name}»`}>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value={SKIP}>Не импортировать</SelectItem>
                        {IMPORT_FIELDS.map((field) => (
                          <SelectItem key={field} value={field}>
                            {IMPORT_FIELD_TITLES[field]}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {dataRows.map((row, index) => (
              <TableRow key={index}>
                {names.map((_, column) => (
                  <TableCell key={column} className="max-w-56 truncate">
                    {row[column] ?? ""}
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      {mapping.query === undefined && (
        <p className="text-sm text-destructive">Выберите колонку с запросами.</p>
      )}
      <Label className="font-normal">
        <Checkbox
          checked={updateExisting}
          onCheckedChange={(checked) => {
            setUpdateExisting(checked === true);
          }}
        />
        Дополнить существующие запросы группой, тегами, целевой страницей и приоритетом из файла
      </Label>
      <ProfilesField value={profileIds} onChange={setProfileIds} profiles={profiles} />
      <DialogFooter className="sm:justify-between">
        <Button variant="outline" onClick={onBack}>
          Другой файл
        </Button>
        <Button disabled={run.isPending || mapping.query === undefined} onClick={submit}>
          Импортировать
        </Button>
      </DialogFooter>
    </div>
  );
}
