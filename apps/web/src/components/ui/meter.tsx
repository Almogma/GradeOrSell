import { cn } from "@/lib/cn";

/** A share as a bar. The number always stands beside it, so it is hidden from readers. */
export function Meter({
  share,
  className,
  color = "bg-action",
}: {
  share: number;
  className?: string;
  color?: string;
}) {
  return (
    <span
      aria-hidden="true"
      className={cn("block h-1.5 overflow-hidden rounded-full bg-raised", className)}
    >
      <span
        className={cn("block h-full rounded-full", color)}
        style={{ width: `${Math.min(100, Math.max(0, share * 100))}%` }}
      />
    </span>
  );
}
