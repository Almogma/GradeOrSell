import { CircleCheck, CircleDashed, CircleX, Clock, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

const looks = {
  good: { icon: CircleCheck, tone: "text-good" },
  waiting: { icon: Clock, tone: "text-muted" },
  off: { icon: CircleDashed, tone: "text-muted" },
  warn: { icon: TriangleAlert, tone: "text-warn" },
  bad: { icon: CircleX, tone: "text-danger" },
} as const;

/** Whether something works. The icon and the words say it, and the colour repeats it. */
export function Status({ state, children }: { state: keyof typeof looks; children: ReactNode }) {
  const { icon: Icon, tone } = looks[state];
  return (
    <span className="inline-flex items-center gap-1.5 text-sm font-medium">
      <Icon size={15} aria-hidden="true" className={cn("shrink-0", tone)} />
      {children}
    </span>
  );
}
