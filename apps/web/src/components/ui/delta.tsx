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
  isEstimate = false,
  className,
}: {
  amount?: number | undefined;
  fraction?: number | undefined;
  currency?: string;
  isUnsure?: boolean;
  /** Of the percentage. */
  digits?: number;
  /** Not known to the cent, so shown in whole units. */
  isEstimate?: boolean;
  className?: string;
}) {
  const format = useFormatter();
  // By the number as it is shown, so that 0% never comes with an arrow.
  const direction =
    amount === undefined || !currency
      ? Math.sign(Number(((fraction ?? 0) * 100).toFixed(digits)))
      : Math.sign(Number(amount.toFixed(isEstimate ? 0 : 2)));
  const money = amount !== undefined && currency && (
    <bdi>
      {format.number(amount, {
        style: "currency",
        currency,
        signDisplay: "exceptZero",
        ...(isEstimate && { maximumFractionDigits: 0 }),
      })}
    </bdi>
  );
  const percent = fraction !== undefined && (
    <bdi className={cn(money && "text-xs")}>
      {format.number(fraction, {
        style: "percent",
        maximumFractionDigits: digits,
        signDisplay: "exceptZero",
      })}
    </bdi>
  );
  const Arrow = direction > 0 ? ArrowUpRight : direction < 0 ? ArrowDownRight : Minus;
  return (
    <span
      className={cn(
        "inline-flex flex-wrap items-center gap-x-1 font-medium",
        isUnsure || direction === 0 ? "text-muted" : direction > 0 ? "text-good" : "text-danger",
        className,
      )}
    >
      <span className="inline-flex items-center gap-1 whitespace-nowrap">
        <Arrow size={14} aria-hidden="true" className="shrink-0" />
        {money || percent}
      </span>
      {money && percent}
    </span>
  );
}
