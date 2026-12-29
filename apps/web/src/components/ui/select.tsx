import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/cn";

/**
 * A choice in a toolbar. Its first option says what it is about ("All sets"), so the name is
 * only for screen readers. One that limits the list stands out.
 */
export function Select({
  label,
  isActive = false,
  className,
  children,
  ...props
}: Omit<ComponentProps<"select">, "aria-label"> & {
  label: string;
  isActive?: boolean;
  children: ReactNode;
}) {
  return (
    <select
      aria-label={label}
      className={cn(
        "min-h-control max-w-48 min-w-0 truncate rounded-md border bg-surface ps-2.5 text-sm transition-colors select-arrow hover:border-control",
        isActive ? "border-action text-action" : "border-control/70",
        className,
      )}
      {...props}
    >
      {children}
    </select>
  );
}
