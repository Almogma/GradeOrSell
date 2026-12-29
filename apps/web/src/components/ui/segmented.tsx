"use client";

import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

/** A choice between a few values that are all in sight, such as the period of a chart. */
export function Segmented<Value extends string | number>({
  label,
  value,
  options,
  onChange,
  className,
}: {
  label: string;
  value: Value;
  options: readonly { value: Value; label: ReactNode; title?: string }[];
  onChange: (value: Value) => void;
  className?: string;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className={cn("inline-flex max-w-full gap-0.5 rounded-lg bg-raised p-0.5", className)}
    >
      {options.map((option) => {
        const isChosen = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            aria-pressed={isChosen}
            // The name begins with what is written on it, for people who speak to click.
            aria-label={
              option.title && typeof option.label === "string"
                ? `${option.label}, ${option.title}`
                : option.title
            }
            title={option.title}
            onClick={() => onChange(option.value)}
            className={cn(
              "inline-flex min-h-7 min-w-8 items-center justify-center gap-1.5 rounded-md px-2.5 text-xs font-medium whitespace-nowrap transition-colors pointer-coarse:min-h-10",
              isChosen
                ? "bg-surface text-ink shadow-[0_0_0_1px_var(--control)]"
                : "text-muted hover:text-ink",
            )}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
