// Заглушка для разделов, которые ещё не сделаны.
import { Construction } from "lucide-react";

export function PlaceholderPage({ title, stage }: { title: string; stage: number }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-24 text-center">
      <Construction className="size-10 text-muted-foreground" />
      <p className="text-lg font-medium">Раздел «{title}» в разработке</p>
      <p className="text-sm text-muted-foreground">Появится на этапе {stage}.</p>
    </div>
  );
}
