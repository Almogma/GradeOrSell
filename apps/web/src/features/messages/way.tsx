import type { ReactNode } from "react";

/** One way to get alerts, with what it means and how to start it. */
export function Way({
  name,
  explanation,
  children,
}: {
  name: string;
  explanation: ReactNode;
  children?: ReactNode;
}) {
  return (
    <li className="grid gap-3 px-3 py-2.5 sm:grid-cols-[1fr_auto] sm:items-center">
      <div className="min-w-0">
        <h3 className="text-sm font-medium">{name}</h3>
        <div role="status" className="text-xs text-muted">
          {explanation}
        </div>
      </div>
      {children}
    </li>
  );
}
