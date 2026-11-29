// Вкладка «Ключ API»: ключ jsonseo хранится в Диспетчере учётных данных Windows.
import { KeyRound } from "lucide-react";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useApiKeyStatus, useBalance, useDeleteApiKey, useSaveApiKey } from "@/api/jsonseo";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { formatRub } from "@/lib/money";

const SOURCE_TITLES: Record<string, string> = {
  keyring: "Диспетчер учётных данных Windows",
  env: "переменная PT_JSONSEO_API_KEY (.env)",
};

export function ApiKeyTab() {
  const status = useApiKeyStatus();
  const configured = status.data?.configured ?? false;
  const balance = useBalance(configured);
  const save = useSaveApiKey();
  const remove = useDeleteApiKey();
  const [key, setKey] = useState("");
  const [confirmOpen, setConfirmOpen] = useState(false);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate(key, {
      onSuccess: (saved) => {
        toast.success(`Ключ проверен и сохранён. Баланс: ${formatRub(saved.balance.balance)}`);
        setKey("");
      },
      onError: (error) => {
        toast.error(describeError(error));
      },
    });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Ключ API jsonseo.ru</CardTitle>
        <CardDescription>
          Ключ берётся в личном кабинете jsonseo.ru. Он хранится в Диспетчере учётных данных
          Windows, а не в файлах программы, и никуда не отправляется, кроме jsonseo.ru.
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-6">
        {status.isLoading ? (
          <Skeleton className="h-12 w-full" />
        ) : configured && status.data ? (
          <div className="grid gap-1 text-sm">
            <div className="flex items-center gap-2">
              <KeyRound className="size-4" />
              <span className="font-mono">{status.data.masked}</span>
              <Badge variant="success">задан</Badge>
            </div>
            {status.data.source && (
              <p className="text-muted-foreground">
                Хранится: {SOURCE_TITLES[status.data.source] ?? status.data.source}
              </p>
            )}
            <p>
              Баланс:{" "}
              {balance.isLoading
                ? "…"
                : balance.isError
                  ? describeError(balance.error)
                  : balance.data && formatRub(balance.data.balance)}
            </p>
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">Ключ не задан — проверки не запустятся.</p>
        )}

        <form className="grid max-w-md gap-2" onSubmit={submit}>
          <Label htmlFor="api-key">{configured ? "Заменить ключ" : "Ключ API"}</Label>
          <div className="flex gap-2">
            <Input
              id="api-key"
              type="password"
              autoComplete="off"
              value={key}
              onChange={(event) => {
                setKey(event.target.value);
              }}
            />
            <Button type="submit" disabled={save.isPending || key.trim() === ""}>
              Проверить и сохранить
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">
            Перед сохранением ключ проверяется запросом баланса — это бесплатно.
          </p>
        </form>

        {configured && status.data?.source === "keyring" && (
          <div>
            <Button
              variant="outline"
              onClick={() => {
                setConfirmOpen(true);
              }}
            >
              Удалить ключ
            </Button>
          </div>
        )}
      </CardContent>
      <ConfirmDialog
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        title="Удалить ключ API?"
        description="Без ключа проверки позиций не запустятся. Ключ можно будет ввести заново."
        confirmLabel="Удалить"
        pending={remove.isPending}
        onConfirm={() => {
          remove.mutate(undefined, {
            onSuccess: () => {
              toast.success("Ключ удалён");
              setConfirmOpen(false);
            },
            onError: (error) => {
              toast.error(describeError(error));
            },
          });
        }}
      />
    </Card>
  );
}
