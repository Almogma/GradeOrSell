import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

/** Instead of a list that has nothing: what will be here, and the way to get there. */
export function Empty({
  icon: Icon,
  title,
  className,
  children,
}: {
  icon: LucideIcon;
  title: ReactNode;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <div
      className={cn(
        "grid justify-items-center gap-3 rounded-xl border border-dashed border-control/60 px-6 py-10 text-center",
        className,
      )}
    >
      <span className="grid size-10 place-items-center rounded-lg bg-raised text-muted">
        <Icon size={20} aria-hidden="true" />
      </span>
      <h2 className="max-w-md text-base font-medium">{title}</h2>
      {children && (
        <div className="flex max-w-md flex-wrap items-center justify-center gap-2 text-sm text-muted">
          {children}
        </div>
      )}
    </div>
  );
}
