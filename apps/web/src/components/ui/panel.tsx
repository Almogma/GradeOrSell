import { useId, type ReactNode } from "react";
import { cn } from "@/lib/cn";

/** A box with a heading. `flush` lets a table or a list reach the edges. */
export function Panel({
  title,
  note,
  actions,
  flush = false,
  className,
  children,
}: {
  title: ReactNode;
  note?: ReactNode;
  actions?: ReactNode;
  flush?: boolean;
  className?: string;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section aria-labelledby={id} className={cn("flex min-w-0 flex-col panel", className)}>
      <div className="flex min-h-12 flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2">
        <div className="min-w-0">
          <h2 id={id} className="text-lg font-semibold">
            {title}
          </h2>
          {note && <p className="text-xs text-muted">{note}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
      <div className={cn("min-w-0 grow", !flush && "px-4 pt-1 pb-4")}>{children}</div>
    </section>
  );
}
