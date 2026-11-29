// Массовое действие над выбранными запросами: группа, теги, профили, приоритет, удаление.
import { useState } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useBulkAction, useGroups, usePriorities } from "@/api/queries";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { BulkAction, ProfileOut } from "@/types/api";

import { GroupField, PriorityField, ProfilesField, TagsField } from "./fields";
import { parseTags } from "./query-utils";

export const BULK_TITLES: Record<BulkAction, string> = {
  set_group: "Изменить группу",
  add_tags: "Добавить теги",
  remove_tags: "Убрать теги",
  set_profiles: "Изменить профили",
  set_priority: "Изменить приоритет",
  delete: "Удалить",
};

interface BulkActionDialogProps {
  action: BulkAction | undefined;
  onClose: () => void;
  projectId: number;
  queryIds: readonly number[];
  profiles: readonly ProfileOut[];
  /** Действие выполнено (например, снять выбор). */
  onDone: () => void;
}

export function BulkActionDialog({
  action,
  onClose,
  projectId,
  queryIds,
  profiles,
  onDone,
}: BulkActionDialogProps) {
  return (
    <Dialog
      open={action !== undefined}
      onOpenChange={(open) => {
        if (!open) {
          onClose();
        }
      }}
    >
      <DialogContent>
        {action && (
          <BulkForm
            action={action}
            projectId={projectId}
            queryIds={queryIds}
            profiles={profiles}
            onDone={() => {
              onDone();
              onClose();
            }}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

function BulkForm({
  action,
  projectId,
  queryIds,
  profiles,
  onDone,
}: {
  action: BulkAction;
  projectId: number;
  queryIds: readonly number[];
  profiles: readonly ProfileOut[];
  onDone: () => void;
}) {
  const bulk = useBulkAction(projectId);
  const groups = useGroups(projectId);
  const priorities = usePriorities();
  const [group, setGroup] = useState("");
  const [tags, setTags] = useState("");
  const [profileIds, setProfileIds] = useState<number[]>([]);
  const [priorityId, setPriorityId] = useState<number | null>(null);

  const submit = () => {
    bulk.mutate(
      {
        query_ids: [...queryIds],
        action,
        group_name: group.trim() || null,
        tag_names: parseTags(tags),
        profile_ids: profileIds,
        priority_id: priorityId,
      },
      {
        onSuccess: (result) => {
          toast.success(
            action === "delete"
              ? `Удалено запросов: ${result.affected}`
              : `Изменено запросов: ${result.affected}`,
          );
          onDone();
        },
        onError: (error) => {
          toast.error(describeError(error));
        },
      },
    );
  };

  const tagsMissing =
    (action === "add_tags" || action === "remove_tags") && !parseTags(tags).length;

  return (
    <div className="grid gap-4">
      <DialogHeader>
        <DialogTitle>{BULK_TITLES[action]}</DialogTitle>
        <DialogDescription>
          {action === "delete"
            ? `Удалить выбранные запросы (${queryIds.length}) вместе с историей позиций? Отменить это нельзя.`
            : `Выбрано запросов: ${queryIds.length}.`}
        </DialogDescription>
      </DialogHeader>
      {action === "set_group" && (
        <GroupField value={group} onChange={setGroup} groups={groups.data ?? []} />
      )}
      {(action === "add_tags" || action === "remove_tags") && (
        <TagsField value={tags} onChange={setTags} />
      )}
      {action === "set_profiles" && (
        <ProfilesField value={profileIds} onChange={setProfileIds} profiles={profiles} />
      )}
      {action === "set_priority" && (
        <PriorityField
          value={priorityId}
          onChange={setPriorityId}
          priorities={priorities.data ?? []}
        />
      )}
      <DialogFooter>
        <Button
          variant={action === "delete" ? "destructive" : "default"}
          disabled={bulk.isPending || tagsMissing}
          onClick={submit}
        >
          {action === "delete" ? "Удалить" : "Применить"}
        </Button>
      </DialogFooter>
    </div>
  );
}
