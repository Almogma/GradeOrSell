"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useMoney } from "@/features/cards/describe";
import { cn } from "@/lib/cn";
import type { GradePlate } from "./series";

/** Every grade side by side, as on a row of plates: what it sells for, and how many exist. */
export function GradeRail({ plates }: { plates: GradePlate[] }) {
  const t = useTranslations("market");
  const format = useFormatter();
  const money = useMoney();
  const unknown = (
    <>
      <span aria-hidden="true">–</span>
      <span className="sr-only">{t("unknown")}</span>
    </>
  );
  const cell = "border-line px-4 not-nth-2:border-s";
  const head = "sticky start-0 z-10 bg-surface pe-4 text-start font-normal text-muted";
  return (
    <div
      role="region"
      aria-label={t("grades")}
      // Wider than a phone, so that the keyboard has to be able to scroll it.
      tabIndex={0}
      // `relative`: what only a screen reader sees would otherwise widen the page.
      className="relative isolate overflow-x-auto rounded-xl border border-line bg-surface py-4 ps-4"
    >
      <table className="w-full text-center whitespace-nowrap">
        <thead>
          <tr>
            <th scope="col" className={head}>
              <bdi>PSA</bdi>
            </th>
            {plates.map(({ grade }) => (
              <th
                key={grade}
                scope="col"
                className={cn(cell, "text-3xl font-semibold", grade === "10" && "text-(--gold)")}
              >
                <bdi className={cn(grade === "10" && "gilded")}>{grade}</bdi>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row" className={head}>
              {t("price")}
            </th>
            {plates.map(({ grade, price }) => (
              <td key={grade} className={cn(cell, "py-1 text-xl", !price && "text-muted")}>
                {price ? <bdi>{money(price.amount, price.currency)}</bdi> : unknown}
              </td>
            ))}
          </tr>
          <tr>
            <th scope="row" className={head}>
              POP
            </th>
            {plates.map(({ grade, count }) => (
              <td key={grade} className={cn(cell, "text-lg", !count && "text-muted")}>
                {count === undefined ? unknown : format.number(count)}
              </td>
            ))}
          </tr>
        </tbody>
      </table>
    </div>
  );
}

const RADIUS = 52;
const AROUND = 2 * Math.PI * RADIUS;

/** How large a part of all graded copies got a 10, as a gold ring. */
export function GemRate({ rate, total }: { rate: number; total: number }) {
  const t = useTranslations("market");
  const format = useFormatter();
  const percent = format.number(rate, { style: "percent", maximumFractionDigits: 1 });
  return (
    <div className="flex items-center gap-4 lg:flex-col lg:gap-2 lg:text-center">
      <div className="relative grid size-32 shrink-0 place-items-center">
        <svg viewBox="0 0 120 120" className="absolute inset-0 -rotate-90" aria-hidden="true">
          <circle cx={60} cy={60} r={RADIUS} className="fill-none stroke-line" strokeWidth={5} />
          <circle
            cx={60}
            cy={60}
            r={RADIUS}
            className="fill-none stroke-(--gold)"
            strokeWidth={5}
            strokeDasharray={`${rate * AROUND} ${AROUND}`}
          />
        </svg>
        <bdi className="gilded text-3xl font-semibold">{percent}</bdi>
      </div>
      <p className="max-w-52 text-lg leading-snug">
        {t("gemRate")}
        <span className="block text-base text-muted">{t("gemRateOf", { count: total })}</span>
      </p>
    </div>
  );
}
