// Изменение одного запроса.
import { useState } from "react";
import { toast } from "sonner";

import { describeError } from "@/api/client";
import { useGroups, usePriorities, useUpdateQuery } from "@/api/queries";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { ProfileOut, QueryOut } from "@/types/api";

import { GroupField, PriorityField, ProfilesField, TagsField, TargetUrlField } from "./fields";
import { parseTags } from "./query-utils";

interface EditQueryDialogProps {
  query: QueryOut | undefined;
  onClose: () => void;
  projectId: number;
  profiles: readonly ProfileOut[];
}

export function EditQueryDialog({ query, onClose, projectId, profiles }: EditQueryDialogProps) {
  return (
    <Dialog
      open={query !== undefined}
      onOpenChange={(open) => {
        if (!open) {
          onClose();
        }
      }}
    >
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>Изменить запрос</DialogTitle>
        </DialogHeader>
        {query && (
          <EditForm query={query} projectId={projectId} profiles={profiles} onDone={onClose} />
        )}
      </DialogContent>
    </Dialog>
  );
}

function EditForm({
  query,
  projectId,
  profiles,
  onDone,
}: {
  query: QueryOut;
  projectId: number;
  profiles: readonly ProfileOut[];
  onDone: () => void;
}) {
  const update = useUpdateQuery(projectId);
  const groups = useGroups(projectId);
  const priorities = usePriorities();
  const [text, setText] = useState(query.text);
  const [group, setGroup] = useState(query.group_name ?? "");
  const [tags, setTags] = useState(query.tags.map((tag) => tag.name).join(", "));
  const [targetUrl, setTargetUrl] = useState(query.target_url ?? "");
  const [priorityId, setPriorityId] = useState<number | null>(query.priority_id ?? null);
  const [profileIds, setProfileIds] = useState<number[]>(query.profile_ids);

  const submit = () => {
    update.mutate(
      {
        id: query.id,
        data: {
          text,
          group_name: group.trim() || null,
          tag_names: parseTags(tags),
          target_url: targetUrl.trim() || null,
          priority_id: priorityId,
          profile_ids: profileIds,
        },
      },
      {
        onSuccess: () => {
          toast.success("Запрос сохранён");
          onDone();
        },
        onError: (error) => {
          toast.error(describeError(error));
        },
      },
    );
  };

  return (
    <div className="grid gap-4">
      <div className="grid gap-2">
        <Label htmlFor="edit-query-text">Запрос</Label>
        <Input
          id="edit-query-text"
          value={text}
          onChange={(event) => {
            setText(event.target.value);
          }}
        />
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
        <Button disabled={update.isPending || text.trim() === ""} onClick={submit}>
          Сохранить
        </Button>
      </DialogFooter>
    </div>
  );
}
