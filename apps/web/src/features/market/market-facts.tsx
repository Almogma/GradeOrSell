"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Meter } from "@/components/ui/meter";
import { Skeleton } from "@/components/ui/notice";
import { useMoney } from "@/features/cards/describe";
import { cardPrice, cardSales } from "@/features/cards/queries";
import { cardPopulation, cardWorth } from "@/features/graded-sales/queries";
import { nameOfSource } from "@/features/graded-sales/sources";
import type { Card } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { DAYS, liquidity } from "./liquidity";
import { gemRate } from "./series";

/** How easily this printing sells, how much its price moves and how many copies were graded. */
export function MarketFacts({ item, className }: { item: Card; className?: string }) {
  const cardId = item.id;
  const isRaw = item.copy_info.grading_company === null && !item.sold_on;
  const t = useTranslations("market");
  const prices = useTranslations("prices");
  const format = useFormatter();
  const money = useMoney();
  const price = useQuery(cardPrice(cardId));
  const sales = useQuery(cardSales(cardId));
  const population = useQuery(cardPopulation(cardId));
  const worth = useQuery({ ...cardWorth(cardId), enabled: isRaw });
  // Each part has its own message where it is the subject of its box.
  if (price.isError || sales.isError || population.isError || worth.isError) return null;
  if (!price.data || !sales.data || !population.data || (isRaw && !worth.data)) {
    return (
      <div className={className}>
        <Skeleton className="h-60" />
      </div>
    );
  }
  const { analysis, product } = price.data;
  const { level, count, source, volume, currency, newest } = liquidity(
    sales.data,
    worth.data?.price.prices,
  );
  const gems = gemRate(population.data);
  const day = (date: string) =>
    format.dateTime(new Date(date), { dateStyle: "medium", timeZone: "UTC" });
  const isFrozen = analysis?.confidence.doubts.includes("frozen");
  const year = analysis?.ranges.at(-1);
  const facts: [string, ReactNode, ReactNode?][] = [
    [
      t("liquidity"),
      t(`liquidity_${level}`),
      source
        ? t("salesBySource", { count, days: DAYS, source: nameOfSource(source) })
        : t("salesInDays", { count, days: DAYS }),
    ],
    [
      t("volume"),
      count > 0 && currency ? <bdi>{money(String(volume), currency)}</bdi> : null,
      t("volumeHint", { days: DAYS }),
    ],
    [t("lastSale"), newest && day(newest)],
    [
      t("volatility"),
      analysis?.volatility && !isFrozen ? prices(`short_${analysis.volatility.stability}`) : null,
      analysis?.volatility &&
        !isFrozen &&
        t("weekly", {
          change: format.number(Number(analysis.volatility.weekly), {
            style: "percent",
            maximumFractionDigits: 1,
          }),
        }),
    ],
    [
      year ? t("rangeOf", { days: year.days }) : t("rangeName"),
      year && product && (
        <bdi>
          {money(year.low, product.currency)} – {money(year.high, product.currency)}
        </bdi>
      ),
      "RAW",
    ],
  ];
  return (
    <div className={className}>
      <h3 className="sr-only">{t("facts")}</h3>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3 xl:grid-cols-1">
        {facts.map(([name, value, note]) => (
          <div key={name} className="min-w-0 xl:flex xl:justify-between xl:gap-3">
            <dt className="text-xs text-muted xl:text-sm">{name}</dt>
            <dd className="text-sm font-medium xl:text-end">
              {value ? (
                <>
                  {value}
                  {note && <span className="block text-xs font-normal text-muted">{note}</span>}
                </>
              ) : (
                <span className="font-normal text-muted">{t("unknown")}</span>
              )}
            </dd>
          </div>
        ))}
        {gems && (
          <div className={cn("col-span-full border-t border-line pt-3")}>
            <dt className="text-xs text-muted xl:text-sm">{t("gemRate")}</dt>
            <dd className="mt-0.5">
              <bdi className="text-2xl font-semibold">
                {format.number(gems.rate, { style: "percent", maximumFractionDigits: 1 })}
              </bdi>{" "}
              <span className="text-xs text-muted">{t("gemRateOf", { count: gems.total })}</span>
              <Meter share={gems.rate} color="bg-grade-ten" className="mt-1.5" />
            </dd>
          </div>
        )}
      </dl>
    </div>
  );
}
