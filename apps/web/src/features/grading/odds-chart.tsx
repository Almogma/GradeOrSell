"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useId, useState } from "react";
import { useSignedMoney } from "./result";

const WIDTH = 600;
const HEIGHT = 180;
const PAD = 14;

/**
 * The expected gain for every chance of the top grade, a straight line between never and
 * always. The slider reads any point of it, with a mouse, a finger or the keyboard.
 */
export function OddsChart({
  without,
  withTop,
  assumed,
  currency,
}: {
  without: number;
  withTop: number;
  /** The user's own chance of the top grade, in percent. The chart starts there. */
  assumed: number;
  currency: string;
}) {
  const t = useTranslations("grading");
  const format = useFormatter();
  const signed = useSignedMoney(currency);
  const id = useId();
  const [picked, setPicked] = useState<number>();
  const chance = picked ?? Math.round(assumed);

  const gain = without + (withTop - without) * (chance / 100);
  const top = Math.max(0, without, withTop);
  const bottom = Math.min(0, without, withTop);
  const x = (percent: number) => PAD + (percent / 100) * (WIDTH - 2 * PAD);
  const y = (amount: number) => PAD + ((top - amount) / (top - bottom || 1)) * (HEIGHT - 2 * PAD);
  const breakEven = without < 0 && withTop > 0 ? (-without / (withTop - without)) * 100 : null;

  return (
    <figure className="mt-6">
      <figcaption id={`${id}-title`} className="text-sm font-semibold">
        {t("chartTitle")}
      </figcaption>
      {/* Left to right in every language, like the slider under it. */}
      <div dir="ltr">
        <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="mt-2 w-full" aria-hidden="true">
          <line
            x1={x(0)}
            x2={x(100)}
            y1={y(0)}
            y2={y(0)}
            className="stroke-control"
            strokeDasharray="4 4"
          />
          <line
            x1={x(0)}
            x2={x(100)}
            y1={y(without)}
            y2={y(withTop)}
            className="stroke-ink"
            strokeWidth={2}
            strokeLinecap="round"
          />
          {breakEven !== null && (
            <circle
              cx={x(breakEven)}
              cy={y(0)}
              r={5}
              className="fill-surface stroke-ink"
              strokeWidth={2}
            />
          )}
          <line x1={x(chance)} x2={x(chance)} y1={0} y2={HEIGHT} className="stroke-line" />
          <circle
            cx={x(chance)}
            cy={y(gain)}
            r={7}
            className="fill-action stroke-surface"
            strokeWidth={2}
          />
        </svg>
        <input
          type="range"
          min={0}
          max={100}
          value={chance}
          onChange={(event) => setPicked(Number(event.target.value))}
          aria-labelledby={`${id}-title`}
          aria-valuetext={`${chance}%, ${signed(String(gain)) ?? ""}`}
          className="h-11 w-full accent-action"
        />
      </div>
      <output className="block text-sm">
        {t("chartReading", {
          chance: format.number(chance / 100, { style: "percent" }),
          amount: signed(String(gain)) ?? "",
        })}
      </output>
    </figure>
  );
}
