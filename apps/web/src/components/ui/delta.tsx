"use client";

import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { useFormatter } from "next-intl";
import { cn } from "@/lib/cn";

/**
 * A gain or a loss. The sign and the arrow say the same as the colour. `isUnsure` keeps a
 * number that cannot be relied on grey.
 */
export function Delta({
  amount,
  fraction,
  currency,
  isUnsure = false,
  digits = 0,
  className,
}: {
  amount?: number | undefined;
  fraction?: number | undefined;
  currency?: string;
  isUnsure?: boolean;
  /** Of the percentage. */
  digits?: number;
  className?: string;
}) {
  const format = useFormatter();
  const direction = Math.sign(amount ?? fraction ?? 0);
  const Arrow = direction > 0 ? ArrowUpRight : direction < 0 ? ArrowDownRight : Minus;
  return (
    <span
      className={cn(
        "inline-flex flex-wrap items-center gap-x-1 font-medium",
        isUnsure || direction === 0
          ? "text-muted"
          : direction > 0
            ? "text-good"
            : "text-danger",
        className,
      )}
    >
      <Arrow size={14} aria-hidden="true" className="shrink-0" />
      {amount !== undefined && currency && (
        <bdi>
          {format.number(amount, { style: "currency", currency, signDisplay: "exceptZero" })}
        </bdi>
      )}
      {fraction !== undefined && (
        <bdi className={cn(amount !== undefined && "text-xs opacity-90")}>
          {format.number(fraction, {
            style: "percent",
            maximumFractionDigits: digits,
            signDisplay: "exceptZero",
          })}
        </bdi>
      )}
    </span>
  );
}
