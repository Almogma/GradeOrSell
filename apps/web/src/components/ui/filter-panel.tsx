"use client";

import { ChevronDown, ListFilter } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useState, type ReactNode } from "react";
import { cn } from "@/lib/cn";

/**
 * Fields of a grid that a phone hides behind one button, so that the list itself is in sight.
 * On a wide screen they are always there. `active` is how many of them limit the list.
 */
export function FilterPanel({ active, children }: { active: number; children: ReactNode }) {
  const t = useTranslations("common");
  const id = useId();
  const [open, setOpen] = useState(false);
  return (
    <>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen(!open)}
        className={cn(
          "flex min-h-control items-center gap-2 self-end rounded-md border bg-surface px-3 text-sm font-medium lg:hidden",
          active > 0 ? "border-action text-action" : "border-control",
        )}
      >
        <ListFilter size={18} aria-hidden="true" />
        <span className="flex-1 text-start">{t("filters", { count: active })}</span>
        <ChevronDown
          size={18}
          aria-hidden="true"
          className={cn("transition-transform", open && "rotate-180")}
        />
      </button>
      <div id={id} className={cn(open ? "contents" : "hidden", "lg:contents")}>
        {children}
      </div>
    </>
  );
}
