"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useId, useRef, useState } from "react";
import { cn } from "@/lib/cn";
import { scale } from "./filters";

/** So that dragging it does not ask for a list at every step. */
const REST = 250;

const steps = Array.from(
  { length: (scale.max - scale.min) / scale.step + 1 },
  (_, index) => scale.min + index * scale.step,
);

/**
 * What a PSA 10 has to bring at least. The bars show where the cards are, and together with the
 * count they answer while it is dragged, before the list does.
 */
export function GainScale({
  value,
  spread,
  onChange,
}: {
  value: number;
  /** How many cards are at each step. Undefined while they load. */
  spread: readonly number[] | undefined;
  onChange: (value: number) => void;
}) {
  const t = useTranslations("worthBuying");
  const format = useFormatter();
  const id = useId();
  const [picked, setPicked] = useState<number | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  const shown = picked ?? value;
  const percent = (amount: number) => format.number(amount / 100, { style: "percent" });
  const text = t("atLeast", { gain: percent(shown) });
  const pick = (next: number) => {
    setPicked(next);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      onChange(next);
      setPicked(null);
    }, REST);
  };
  const count = (from: number) =>
    steps.reduce((sum, gain, index) => sum + (gain >= from ? (spread?.[index] ?? 0) : 0), 0);
  const most = Math.max(1, ...(spread ?? []));
  return (
    <div className="mb-3 panel px-4 pt-2.5 pb-1">
      <div className="flex items-baseline justify-between gap-4 text-sm">
        <label htmlFor={id} className="font-medium">
          {t("scale")}
        </label>
        <output htmlFor={id} className="text-base font-semibold tabular-nums">
          {text}
        </output>
      </div>
      <p className="min-h-5 text-sm text-muted tabular-nums">
        {spread && t("left", { count: count(shown), all: count(scale.min) })}
      </p>
      <div aria-hidden="true" className="mt-1 flex h-10 items-end">
        {steps.map((gain, index) => {
          const cards = spread?.[index] ?? 0;
          return (
            <span
              key={gain}
              className={cn(
                "mx-px flex-1 rounded-t-sm transition-colors",
                gain >= shown ? "bg-action" : "bg-control/40",
              )}
              // One card among hundreds is still seen.
              style={{ height: cards ? `max(3px, ${(cards / most) * 100}%)` : 0 }}
            />
          );
        })}
      </div>
      <input
        id={id}
        type="range"
        {...scale}
        value={shown}
        onChange={(event) => pick(Number(event.target.value))}
        aria-valuetext={text}
        className="-mt-3 h-11 w-full accent-action"
      />
    </div>
  );
}
