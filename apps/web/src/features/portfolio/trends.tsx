"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { lines } from "@/components/chart/points";
import { NoChart, TimeChart } from "@/components/chart/time-chart";
import { ConvertedNote } from "@/components/converted-note";
import { Delta } from "@/components/ui/delta";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { Segmented } from "@/components/ui/segmented";
import { useMoney } from "@/features/cards/describe";
import type { Part } from "@/features/cards/queries";
import type { Mover, ValueOverTime } from "@/lib/api/client";
import { changeOf } from "./change";
import { movers, periods, valueOverTime, type Period } from "./queries";

/** What the market did to the cards that are owned today. */
export function Performance({
  part,
  days,
  onDays,
  className,
}: {
  part: Part;
  days: Period;
  onDays: (days: Period) => void;
  className?: string;
}) {
  const t = useTranslations("portfolio");
  const value = useQuery(valueOverTime(days, part));
  return (
    <Panel
      title={t("value")}
      {...(className && { className })}
      actions={
        <Segmented
          label={t("period")}
          value={days}
          onChange={onDays}
          options={periods.map((period) => ({
            value: period,
            label: t("daysShort", { days: period }),
            title: t("days", { days: period }),
          }))}
        />
      }
    >
      {value.isPending && <Skeleton className="h-80" />}
      {value.isError && <ErrorNotice error={value.error} />}
      {value.data && <Value value={value.data} days={days} />}
    </Panel>
  );
}

function Value({ value, days }: { value: ValueOverTime; days: Period }) {
  const t = useTranslations("portfolio");
  const prices = useTranslations("prices");
  const format = useFormatter();
  const money = useMoney();
  const [now] = useState(() => Date.now());
  const change = changeOf(value.points);
  const parts = lines(
    value.points.map(({ at, amount }) => ({ observed_at: at, amount })),
    now,
  );
  const points = parts.flat();
  const [first, last] = [points[0], points.at(-1)];
  if (!change || !first || !last) return <NoChart>{t("noHistory")}</NoChart>;
  const { currency } = value;
  const text = (amount: number) => money(String(amount), currency) ?? "";
  const amounts = points.map(({ amount }) => amount);
  return (
    <div className="flex h-full flex-col">
      <p className="mb-2 flex flex-wrap items-baseline gap-x-3">
        {/* Not the value itself: it is of fewer items than the total at the top of the page. */}
        <Delta
          amount={change.amount}
          fraction={change.fraction}
          currency={currency}
          digits={1}
          className="text-3xl font-semibold"
        />
        <span className="text-sm text-muted">{t("days", { days })}</span>
      </p>
      <TimeChart
        series={[{ name: t("value"), tone: "value", look: "steps", parts }]}
        start={first.at}
        end={now}
        className="min-h-64 grow"
        text={text}
        axisText={(amount) =>
          format.number(amount, {
            style: "currency",
            currency,
            maximumFractionDigits: amount < 10 ? 2 : 0,
          })
        }
        label={prices("valueLabel", {
          from: format.dateTime(new Date(first.at), { dateStyle: "medium", timeZone: "UTC" }),
          low: text(Math.min(...amounts)),
          high: text(Math.max(...amounts)),
          now: text(last.amount),
        })}
      />
      <p className="mt-2 text-xs text-muted">
        {t("valueNote", { copies: value.copies, priced: value.priced })}{" "}
        {value.rate_day && <ConvertedNote day={value.rate_day} />}
      </p>
    </div>
  );
}

/** The cards whose price rose and fell the most, by the same period as the chart. */
export function Movers({ part, days }: { part: Part; days: Period }) {
  const t = useTranslations("portfolio");
  const moved = useQuery(movers(days, part));
  if (moved.isError) return <ErrorNotice error={moved.error} />;
  if (!moved.data) {
    return (
      <>
        <Skeleton className="h-72" />
        <Skeleton className="h-72" />
      </>
    );
  }
  const { up, down, currency } = moved.data;
  return (
    <>
      <MoverList title={t("up")} days={days} items={up} currency={currency} />
      <MoverList title={t("down")} days={days} items={down} currency={currency} />
    </>
  );
}

function MoverList({
  title,
  days,
  items,
  currency,
}: {
  title: string;
  days: Period;
  items: Mover[];
  currency: string;
}) {
  const t = useTranslations("portfolio");
  const money = useMoney();
  return (
    <Panel title={title} note={t("days", { days })} flush>
      {items.length === 0 && (
        <p className="border-t border-line px-4 py-6 text-center text-sm text-muted">
          {t("noMovers")}
        </p>
      )}
      <ul className="divide-y divide-line border-t border-line">
        {items.map((item) => (
          <li key={item.card_id}>
            <Link
              href={`/cards/${item.card_id}`}
              className="flex items-center justify-between gap-3 px-4 py-2 hover:bg-raised"
            >
              <span className="min-w-0">
                <span className="cut-end block truncate text-sm font-medium">
                  <bdi>{item.name}</bdi> <bdi className="font-normal text-muted">{item.number}</bdi>
                </span>
                <span className="cut-end block truncate text-xs text-muted">
                  <bdi>{item.set_name}</bdi>
                  {item.copies > 1 && <> · {t("eachOf", { count: item.copies })}</>}
                </span>
              </span>
              <span className="shrink-0 text-end text-sm">
                <Delta
                  amount={Number(item.amount) - Number(item.before)}
                  fraction={Number(item.fraction)}
                  currency={currency}
                  digits={1}
                />
                <bdi className="block text-xs text-muted">{money(item.amount, currency)}</bdi>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
