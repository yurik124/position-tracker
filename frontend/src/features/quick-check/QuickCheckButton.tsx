// Кнопка «Быстрая проверка» в шапке (то же — Ctrl+K).
import { Zap } from "lucide-react";

import { Button } from "@/components/ui/button";
import { WithTooltip } from "@/components/ui/tooltip";
import { useOpenQuickCheck } from "@/lib/quick-check-context";

export function QuickCheckButton() {
  const open = useOpenQuickCheck();
  return (
    <WithTooltip content="Проверить один запрос сразу (Ctrl+K)">
      <Button
        variant="outline"
        size="sm"
        onClick={() => {
          open();
        }}
      >
        <Zap />
        Быстрая проверка
      </Button>
    </WithTooltip>
  );
}
