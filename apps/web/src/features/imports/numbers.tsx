"use client";

import { useFormatter } from "next-intl";
import { Stat, StatStrip } from "@/components/ui/stat";

export type Figure = { label: string; value: number; strong?: boolean };

export function Numbers({ figures }: { figures: Figure[] }) {
  const format = useFormatter();
  return (
    <StatStrip className="grid-cols-2 lg:grid-cols-4">
      {figures.map(({ label, value, strong }) => (
        <Stat
          key={label}
          label={label}
          value={
            strong ? (
              format.number(value)
            ) : (
              <span className="text-muted">{format.number(value)}</span>
            )
          }
        />
      ))}
    </StatStrip>
  );
}
