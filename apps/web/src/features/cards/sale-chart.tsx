"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useId, useState, type PointerEvent } from "react";
import type { Sales, SaleSummary } from "@/lib/api/client";
import { useMoney } from "./describe";
import { bucketKey, chartGroups, nearest, type SalePoint } from "./sale-points";

const WIDTH = 600;
const HEIGHT = 170;
const PAD = 12;

/** Each recorded sale as a dot. No line joins them, because nothing is known in between. */
export function SaleChart({
  sales,
  name,
}: {
  sales: Sales;
  name: (summary: SaleSummary) => string;
}) {
  const t = useTranslations("sales");
  const id = useId();
  const [chosen, setChosen] = useState<string>();
  const groups = chartGroups(sales);
  const shown = groups.find(({ summary }) => bucketKey(summary) === chosen) ?? groups[0];
  if (!shown) return null;
  return (
    <div className="mt-4">
      {groups.length > 1 && (
        <div className="mb-2 flex flex-wrap items-center gap-2 text-sm">
          <label htmlFor={id} className="text-muted">
            {t("chartOf")}
          </label>
          <select
            id={id}
            value={bucketKey(shown.summary)}
            onChange={(event) => setChosen(event.target.value)}
            className="min-h-control rounded-md border border-control bg-surface px-3"
          >
            {groups.map(({ summary }) => (
              <option key={bucketKey(summary)} value={bucketKey(summary)}>
                {name(summary)} · {summary.currency}
              </option>
            ))}
          </select>
        </div>
      )}
      <Dots
        key={bucketKey(shown.summary)}
        points={shown.points}
        summary={shown.summary}
        title={name(shown.summary)}
      />
    </div>
  );
}

function Dots({
  points,
  summary,
  title,
}: {
  points: SalePoint[];
  summary: SaleSummary;
  title: string;
}) {
  const t = useTranslations("sales");
  const format = useFormatter();
  const money = useMoney();
  const [active, setActive] = useState<SalePoint>();
  const [first, last] = [points[0], points.at(-1)];
  if (!first || !last) return null;

  const amounts = points.map(({ amount }) => amount);
  const [low, high] = [Math.min(...amounts), Math.max(...amounts)];
  const x = (at: number) =>
    last.at === first.at
      ? WIDTH / 2
      : PAD + ((at - first.at) / (last.at - first.at)) * (WIDTH - 2 * PAD);
  const y = (amount: number) =>
    high === low ? HEIGHT / 2 : PAD + ((high - amount) / (high - low)) * (HEIGHT - 2 * PAD);
  const follow = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const scale = WIDTH / box.width;
    const [left, top] = [(event.clientX - box.left) * scale, (event.clientY - box.top) * scale];
    setActive(nearest(points, ({ at, amount }) => Math.hypot(x(at) - left, y(amount) - top)));
  };
  const date = (at: number) =>
    format.dateTime(new Date(at), { dateStyle: "medium", timeZone: "UTC" });
  const text = (amount: number) => money(String(amount), summary.currency) ?? "";
  const label = t("chartLabel", {
    name: title,
    count: points.length,
    low: text(low),
    high: text(high),
  });
  return (
    <figure>
      <figcaption className="text-sm text-muted">
        {active ? t("reading", { date: date(active.at), amount: text(active.amount) }) : label}
        {active?.isUnusual && ` · ${t("unusual")}`}
      </figcaption>
      {/* Time runs from left to right in every language. */}
      <div dir="ltr">
        <svg
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          className="mt-2 w-full touch-pan-y"
          role="img"
          aria-label={label}
          onPointerMove={follow}
          onPointerDown={follow}
          onPointerLeave={() => setActive(undefined)}
        >
          <line x1={PAD} x2={WIDTH - PAD} y1={HEIGHT - 1} y2={HEIGHT - 1} className="stroke-line" />
          {summary.value && (
            <line
              x1={PAD}
              x2={WIDTH - PAD}
              y1={y(Number(summary.value))}
              y2={y(Number(summary.value))}
              className="stroke-control"
              strokeDasharray="4 4"
            />
          )}
          {points.map((point) => (
            <circle
              key={point.id}
              cx={x(point.at)}
              cy={y(point.amount)}
              r={point === active ? 10 : 7}
              // An unusual sale is hollow.
              className={point.isUnusual ? "fill-surface stroke-ink" : "fill-ink stroke-surface"}
              strokeWidth={2}
            />
          ))}
        </svg>
        <div className="flex justify-between text-xs text-muted">
          <bdi>{date(first.at)}</bdi>
          <bdi>{date(last.at)}</bdi>
        </div>
      </div>
      {summary.value && (
        <p className="text-xs text-muted">
          {t("medianLine", { amount: text(Number(summary.value)) })}
        </p>
      )}
    </figure>
  );
}
