// Значки поисковой системы и устройства с подсказкой при наведении.
import { Monitor, Smartphone, Tablet, type LucideIcon } from "lucide-react";

import googleLogo from "@/assets/logos/google.svg";
import yandexLogo from "@/assets/logos/yandex.svg";
import { WithTooltip } from "@/components/ui/tooltip";
import { DEVICE_TITLES, ENGINE_TITLES } from "@/lib/labels";
import { cn } from "@/lib/utils";
import type { Device, SearchEngine } from "@/types/api";

/** Логотипы ПС — официальные файлы, добавленные пользователем (инструкция, раздел 13). */
const ENGINE_LOGOS: Record<SearchEngine, string> = {
  yandex: yandexLogo,
  google: googleLogo,
};

const DEVICE_ICONS: Record<Device, LucideIcon> = {
  desktop: Monitor,
  mobile: Smartphone,
  tablet: Tablet,
};

export function EngineIcon({ engine, className }: { engine: SearchEngine; className?: string }) {
  return (
    <WithTooltip content={ENGINE_TITLES[engine]}>
      <img
        src={ENGINE_LOGOS[engine]}
        alt={ENGINE_TITLES[engine]}
        className={cn("size-5 shrink-0 rounded-full", className)}
      />
    </WithTooltip>
  );
}

export function DeviceIcon({ device, className }: { device: Device; className?: string }) {
  const Icon = DEVICE_ICONS[device];
  return (
    <WithTooltip content={DEVICE_TITLES[device]}>
      <span role="img" aria-label={DEVICE_TITLES[device]} className="inline-flex">
        <Icon className={cn("size-4 text-muted-foreground", className)} />
      </span>
    </WithTooltip>
  );
}

/** Профиль коротко: значок ПС, значок устройства и регион; полное название — в подсказке. */
export function ProfileBadge({
  engine,
  device,
  regionName,
  name,
}: {
  engine: SearchEngine;
  device: Device;
  regionName: string;
  name: string;
}) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
      <EngineIcon engine={engine} />
      <DeviceIcon device={device} />
      <WithTooltip content={name}>
        <span className="max-w-32 truncate">{regionName}</span>
      </WithTooltip>
    </span>
  );
}
