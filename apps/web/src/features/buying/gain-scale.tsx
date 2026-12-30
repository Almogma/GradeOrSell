"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useId, useRef, useState } from "react";
import { scale } from "./filters";

/** So that dragging it does not ask for a list at every step. */
const REST = 250;

/** What a PSA 10 has to bring at least. */
export function GainScale({
  value,
  onChange,
}: {
  value: number;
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
      <input
        id={id}
        type="range"
        {...scale}
        value={shown}
        onChange={(event) => pick(Number(event.target.value))}
        aria-valuetext={text}
        className="h-11 w-full accent-action"
      />
    </div>
  );
}
