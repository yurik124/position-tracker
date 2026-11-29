// Добавление запросов списком: по одному в строке, общие группа, теги, страница, приоритет.
import { useState } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useAddQueries, useGroups, usePriorities } from "@/api/queries";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { ProfileOut, QueriesAddResult } from "@/types/api";

import { GroupField, PriorityField, ProfilesField, TagsField, TargetUrlField } from "./fields";
import { ResultSummary } from "./ResultSummary";
import { activeProfileIds, parseTags } from "./query-utils";

interface AddQueriesDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  projectId: number;
  profiles: readonly ProfileOut[];
}

export function AddQueriesDialog({
  open,
  onOpenChange,
  projectId,
  profiles,
}: AddQueriesDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Добавить запросы</DialogTitle>
          <DialogDescription>
            По одному запросу в строке. Дубли (регистр, «ё/е» и лишние пробелы не важны)
            пропускаются.
          </DialogDescription>
        </DialogHeader>
        {open && (
          <AddForm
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

function AddForm({
  projectId,
  profiles,
  onDone,
}: {
  projectId: number;
  profiles: readonly ProfileOut[];
  onDone: () => void;
}) {
  const add = useAddQueries(projectId);
  const groups = useGroups(projectId);
  const priorities = usePriorities();
  const [texts, setTexts] = useState("");
  const [group, setGroup] = useState("");
  const [tags, setTags] = useState("");
  const [targetUrl, setTargetUrl] = useState("");
  const [priorityId, setPriorityId] = useState<number | null>(null);
  const [profileIds, setProfileIds] = useState(() => activeProfileIds(profiles));
  const [result, setResult] = useState<QueriesAddResult | undefined>();

  const lines = texts.split("\n").filter((line) => line.trim() !== "");

  const submit = () => {
    add.mutate(
      {
        texts: texts.split("\n"),
        group_name: group.trim() || null,
        tag_names: parseTags(tags),
        target_url: targetUrl.trim() || null,
        priority_id: priorityId,
        profile_ids: profileIds,
      },
      {
        onSuccess: (data) => {
          toast.success(`Добавлено запросов: ${data.added}`);
          setResult(data);
        },
        onError: (error) => {
          toast.error(describeError(error));
        },
      },
    );
  };

  if (result) {
    return (
      <div className="grid gap-4">
        <ResultSummary result={result} />
        <DialogFooter>
          <Button onClick={onDone}>Готово</Button>
        </DialogFooter>
      </div>
    );
  }

  return (
    <div className="grid gap-4">
      <div className="grid gap-2">
        <Label htmlFor="add-queries-texts">Запросы</Label>
        <Textarea
          id="add-queries-texts"
          className="min-h-40 font-mono"
          value={texts}
          placeholder={"купить ноутбук\nноутбук недорого"}
          onChange={(event) => {
            setTexts(event.target.value);
          }}
        />
        <p className="text-xs text-muted-foreground">Строк: {lines.length}</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <GroupField value={group} onChange={setGroup} groups={groups.data ?? []} />
        <TagsField value={tags} onChange={setTags} />
        <TargetUrlField value={targetUrl} onChange={setTargetUrl} />
        <PriorityField
          value={priorityId}
          onChange={setPriorityId}
          priorities={priorities.data ?? []}
        />
      </div>
      <ProfilesField value={profileIds} onChange={setProfileIds} profiles={profiles} />
      <DialogFooter>
        <Button disabled={add.isPending || lines.length === 0} onClick={submit}>
          Добавить
        </Button>
      </DialogFooter>
    </div>
  );
}
