"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useMoney } from "@/features/cards/describe";
import { cn } from "@/lib/cn";
import type { GradePlate } from "./series";

/** Every grade side by side: what it sells for, and how many exist. */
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
  const cell = "border-line px-3 py-1.5 text-end not-nth-2:border-s";
  const head =
    "sticky start-0 z-10 bg-surface py-1.5 pe-3 text-start font-normal text-muted border-line";
  return (
    <div
      role="region"
      aria-label={t("grades")}
      // Wider than a phone, so that the keyboard has to be able to scroll it.
      tabIndex={0}
      // `relative`: what only a screen reader sees would otherwise widen the page.
      className="relative isolate overflow-x-auto"
    >
      <table className="w-full text-sm whitespace-nowrap">
        <thead>
          <tr className="border-b border-line">
            <th scope="col" className={head}>
              <bdi>PSA</bdi>
            </th>
            {plates.map(({ grade }) => (
              <th key={grade} scope="col" className={cn(cell, "font-semibold")}>
                <bdi>{grade}</bdi>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr className="border-b border-line">
            <th scope="row" className={head}>
              {t("price")}
            </th>
            {plates.map(({ grade, price }) => (
              <td key={grade} className={cn(cell, price ? "font-medium" : "text-muted")}>
                {price ? <bdi>{money(price.amount, price.currency)}</bdi> : unknown}
              </td>
            ))}
          </tr>
          <tr>
            <th scope="row" className={head}>
              {t("population")}
            </th>
            {plates.map(({ grade, count }) => (
              <td key={grade} className={cn(cell, !count && "text-muted")}>
                {count === undefined ? unknown : format.number(count)}
              </td>
            ))}
          </tr>
        </tbody>
      </table>
    </div>
  );
}
