// Кнопка «Справка» в шапке: окно с инструкцией к текущей странице.
import { CircleHelp } from "lucide-react";
import { useState } from "react";
import { useLocation } from "react-router";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { WithTooltip } from "@/components/ui/tooltip";
import { NAV_ITEMS } from "@/lib/navigation";

import { PAGE_HELP } from "./help-content";

export function HelpButton({ title }: { title: string }) {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const help = PAGE_HELP[pathname];
  const stage = NAV_ITEMS.find((item) => item.path === pathname)?.stage;

  return (
    <>
      <WithTooltip content="Справка по странице">
        <Button
          variant="ghost"
          size="icon"
          aria-label="Справка по странице"
          onClick={() => {
            setOpen(true);
          }}
        >
          <CircleHelp />
        </Button>
      </WithTooltip>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Справка: {title}</DialogTitle>
            <DialogDescription>
              {help?.summary ??
                (stage === undefined
                  ? "Для этой страницы справки нет."
                  : `Раздел в разработке — появится на этапе ${stage}.`)}
            </DialogDescription>
          </DialogHeader>
          {help && (
            <div className="grid gap-4 text-sm">
              {help.sections.map((section) => (
                <section key={section.title} className="grid gap-1.5">
                  <h3 className="font-semibold">{section.title}</h3>
                  {section.body}
                </section>
              ))}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
