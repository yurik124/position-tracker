// Поля атрибутов запроса: группа, теги, приоритет, профили — общие для диалогов.
import { useId } from "react";

import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { GroupOut, PriorityOut, ProfileOut } from "@/types/api";

/** Значение «без приоритета» в выпадающем списке (пустую строку Radix не принимает). */
const NO_PRIORITY = "none";

export function GroupField({
  value,
  onChange,
  groups,
}: {
  value: string;
  onChange: (value: string) => void;
  groups: readonly GroupOut[];
}) {
  const id = useId();
  return (
    <div className="grid gap-2">
      <Label htmlFor={id}>Группа</Label>
      <Input
        id={id}
        list={`${id}-list`}
        value={value}
        placeholder="без группы"
        onChange={(event) => {
          onChange(event.target.value);
        }}
      />
      <datalist id={`${id}-list`}>
        {groups.map((group) => (
          <option key={group.id} value={group.name} />
        ))}
      </datalist>
    </div>
  );
}

export function TagsField({
  value,
  onChange,
}: {
  value: string;
  onChange: (value: string) => void;
}) {
  const id = useId();
  return (
    <div className="grid gap-2">
      <Label htmlFor={id}>Теги — через запятую</Label>
      <Input
        id={id}
        value={value}
        placeholder="коммерция, акции"
        onChange={(event) => {
          onChange(event.target.value);
        }}
      />
    </div>
  );
}

export function TargetUrlField({
  value,
  onChange,
}: {
  value: string;
  onChange: (value: string) => void;
}) {
  const id = useId();
  return (
    <div className="grid gap-2">
      <Label htmlFor={id}>Целевая страница</Label>
      <Input
        id={id}
        value={value}
        placeholder="https://example.ru/catalog/ или /catalog/"
        onChange={(event) => {
          onChange(event.target.value);
        }}
      />
    </div>
  );
}

export function PriorityField({
  value,
  onChange,
  priorities,
}: {
  value: number | null;
  onChange: (value: number | null) => void;
  priorities: readonly PriorityOut[];
}) {
  return (
    <div className="grid gap-2">
      <Label>Приоритет</Label>
      <Select
        value={value === null ? NO_PRIORITY : String(value)}
        onValueChange={(selected) => {
          onChange(selected === NO_PRIORITY ? null : Number(selected));
        }}
      >
        <SelectTrigger className="w-full" aria-label="Приоритет">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={NO_PRIORITY}>Без приоритета</SelectItem>
          {priorities.map((priority) => (
            <SelectItem key={priority.id} value={String(priority.id)}>
              {priority.name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

export function ProfilesField({
  value,
  onChange,
  profiles,
}: {
  value: readonly number[];
  onChange: (value: number[]) => void;
  profiles: readonly ProfileOut[];
}) {
  if (profiles.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        В проекте нет профилей — создайте их в «Настройки → Профили».
      </p>
    );
  }
  return (
    <fieldset className="grid gap-2">
      <legend className="mb-1 text-sm font-medium">Профили проверки</legend>
      {profiles.map((profile) => (
        <Label key={profile.id} className="font-normal">
          <Checkbox
            checked={value.includes(profile.id)}
            onCheckedChange={(checked) => {
              onChange(
                checked === true
                  ? [...value, profile.id]
                  : value.filter((profileId) => profileId !== profile.id),
              );
            }}
          />
          {profile.name}
          {profile.is_active === false && <span className="text-muted-foreground">(выключен)</span>}
        </Label>
      ))}
    </fieldset>
  );
}
