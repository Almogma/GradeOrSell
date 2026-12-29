"use client";

import { useFormatter } from "next-intl";
import { cn } from "@/lib/cn";

export type Figure = { label: string; value: number; strong?: boolean };

export function Numbers({ figures }: { figures: Figure[] }) {
  const format = useFormatter();
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line lg:grid-cols-4">
      {figures.map(({ label, value, strong }) => (
        <div key={label} className="flex flex-col-reverse justify-end gap-1 bg-surface p-4">
          <dt className="text-sm text-muted">{label}</dt>
          <dd className={cn("font-semibold text-3xl", !strong && "text-muted")}>
            {format.number(value)}
          </dd>
        </div>
      ))}
    </dl>
  );
}
