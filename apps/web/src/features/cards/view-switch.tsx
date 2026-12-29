"use client";

import { LayoutGrid, List } from "lucide-react";
import { useTranslations } from "next-intl";
import { cn } from "@/lib/cn";
import { views, type View } from "./filters";

const viewIcons = { list: List, grid: LayoutGrid };

/** Rows or pictures. */
export function ViewSwitch({ view, onChange }: { view: View; onChange: (view: View) => void }) {
  const t = useTranslations("cards");
  return (
    <div role="group" aria-label={t("view")} className="flex">
      {views.map((name) => {
        const Icon = viewIcons[name];
        return (
          <button
            key={name}
            type="button"
            aria-pressed={view === name}
            aria-label={t(`view_${name}`)}
            onClick={() => onChange(name)}
            className={cn(
              "grid size-control place-items-center rounded-md",
              view === name ? "bg-raised text-ink" : "text-muted hover:text-ink",
            )}
          >
            <Icon size={19} aria-hidden="true" />
          </button>
        );
      })}
    </div>
  );
}
