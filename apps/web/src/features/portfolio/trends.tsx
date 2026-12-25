"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { ConvertedNote } from "@/components/converted-note";
import { SelectField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useMoney } from "@/features/cards/describe";
import { PriceChart } from "@/features/cards/price-chart";
import type { Part } from "@/features/cards/queries";
import { useSignedMoney } from "@/features/grading/result";
import type { Mover, ValueOverTime } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { changeOf } from "./change";
import { movers, periods, valueOverTime, type Period } from "./queries";

const panel = "min-w-0 rounded-xl border border-line bg-surface p-5";

/** What the market did to the cards that are owned today. */
export function Trends({ part }: { part: Part }) {
  const t = useTranslations("portfolio");
  const [days, setDays] = useState<Period>(30);
  const value = useQuery(valueOverTime(days, part));
  const moved = useQuery(movers(days, part));
  return (
    <section aria-labelledby="trends-title" className="mb-8">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <h2 id="trends-title" className="label-type text-xl">
          {t("trends")}
        </h2>
        <SelectField
          label={t("period")}
          value={days}
          onChange={(event) => setDays(Number(event.target.value) as Period)}
        >
          {periods.map((period) => (
            <option key={period} value={period}>
              {t("days", { days: period })}
            </option>
          ))}
        </SelectField>
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        <div className={cn(panel, "xl:col-span-2")}>
          <h3 className="font-semibold">{t("value")}</h3>
          {value.isPending && <Skeleton className="mt-4 h-48" />}
          {value.isError && <ErrorNotice error={value.error} />}
          {value.data && <Value key={value.data.points[0]?.at} value={value.data} />}
        </div>
        {moved.isError && <ErrorNotice error={moved.error} />}
        {moved.data && (
          <>
            <Movers title={t("up")} items={moved.data.up} currency={moved.data.currency} />
            <Movers title={t("down")} items={moved.data.down} currency={moved.data.currency} />
          </>
        )}
      </div>
    </section>
  );
}

function useSignedPercent() {
  const format = useFormatter();
  return (fraction: number) =>
    format.number(fraction, {
      style: "percent",
      maximumFractionDigits: 1,
      signDisplay: "exceptZero",
    });
}

const tone = (amount: number) =>
  amount > 0 ? "text-good" : amount < 0 ? "text-danger" : "text-ink";

function Value({ value }: { value: ValueOverTime }) {
  const t = useTranslations("portfolio");
  const signed = useSignedMoney(value.currency);
  const percent = useSignedPercent();
  const change = changeOf(value.points);
  if (!change) return <p className="mt-2 text-muted">{t("noHistory")}</p>;
  return (
    <>
      <p className={cn("mt-1 text-2xl font-semibold", tone(change.amount))}>
        <bdi>{signed(String(change.amount))}</bdi>{" "}
        <span className="text-base">
          <bdi>{percent(change.fraction)}</bdi>
        </span>
      </p>
      <PriceChart
        history={value.points.map(({ at, amount }) => ({ observed_at: at, amount }))}
        currency={value.currency}
        label="valueLabel"
      />
      <p className="mt-3 text-sm text-muted">
        {t("valueNote", { copies: value.copies, priced: value.priced })}{" "}
        {value.rate_day && <ConvertedNote day={value.rate_day} />}
      </p>
    </>
  );
}

function Movers({ title, items, currency }: { title: string; items: Mover[]; currency: string }) {
  const t = useTranslations("portfolio");
  const money = useMoney();
  const signed = useSignedMoney(currency);
  const percent = useSignedPercent();
  return (
    <div className={panel}>
      <h3 className="font-semibold">{title}</h3>
      {items.length === 0 && <p className="mt-2 text-muted">{t("noMovers")}</p>}
      <ul className="mt-2 divide-y divide-line">
        {items.map((item) => {
          const change = Number(item.amount) - Number(item.before);
          return (
            <li key={item.card_id}>
              <Link
                href={`/cards/${item.card_id}`}
                className="flex justify-between gap-4 py-3 hover:underline"
              >
                <span className="min-w-0">
                  <bdi className="font-semibold break-words">{item.name}</bdi>{" "}
                  <bdi className="text-sm whitespace-nowrap">{item.number}</bdi>
                  <span className="block text-sm break-words text-muted">
                    <bdi>{item.set_name}</bdi>
                    {item.copies > 1 && <> · {t("eachOf", { count: item.copies })}</>}
                  </span>
                </span>
                <span className="shrink-0 text-end">
                  <span className={cn("block font-semibold", tone(change))}>
                    <bdi>{signed(String(change))}</bdi>
                  </span>
                  <span className="block text-sm text-muted">
                    <bdi>{percent(Number(item.fraction))}</bdi> ·{" "}
                    <bdi>{money(item.amount, currency)}</bdi>
                  </span>
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
