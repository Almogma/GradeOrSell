import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

/** One number with its name. The small print below says what it counts. */
export function Stat({
  label,
  value,
  note,
  isMain = false,
  className,
}: {
  label: ReactNode;
  value: ReactNode;
  note?: ReactNode;
  isMain?: boolean;
  className?: string;
}) {
  return (
    <div className={cn("min-w-0", className)}>
      <dt className="caption">{label}</dt>
      <dd
        className={cn(
          "mt-0.5 font-semibold wrap-anywhere",
          isMain ? "text-4xl tracking-tight" : "text-2xl",
        )}
      >
        {value}
      </dd>
      {note && <dd className="mt-0.5 text-xs text-muted">{note}</dd>}
    </div>
  );
}

/** Several numbers in one box, with a line between them. */
export function StatStrip({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <dl
      className={cn(
        // Borders and not gaps, because a gap of one pixel can vanish when the browser is zoomed.
        "grid overflow-hidden rounded-xl border border-line bg-surface *:-ms-px *:-mt-px *:border-s *:border-t *:border-line *:px-4 *:py-3",
        className,
      )}
    >
      {children}
    </dl>
  );
}
