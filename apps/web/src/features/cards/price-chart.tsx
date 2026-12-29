"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useId, useState, type PointerEvent } from "react";
import type { CardPrice } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { useMoney } from "./describe";
import { after, lines, valueAt, type PricePoint } from "./price-history";

const WIDTH = 600;
const HEIGHT = 170;
const PAD = 10;

/** Prices stay the same until they change, so the line moves in steps. */
export function PriceChart({
  history,
  currency,
  label = "chartLabel",
  days,
}: {
  history: CardPrice["history"];
  currency: string | null;
  label?: "chartLabel" | "valueLabel";
  /** Only the last ones. Everything when it is left out. */
  days?: number | undefined;
}) {
  const t = useTranslations("prices");
  const format = useFormatter();
  const money = useMoney();
  // Fixed when the chart appears, so that it does not move on every render.
  const [now] = useState(() => Date.now());
  const [moment, setMoment] = useState<number>();
  const shade = useId();
  const all = lines(history, now);
  const parts = days === undefined ? all : after(all, now - days * 24 * 60 * 60 * 1000);
  const points = parts.flat();
  const [first] = points;
  if (!first) return null;

  // As the percentages beside it say: more or less than at its start.
  const isDown = (points.at(-1)?.amount ?? 0) < first.amount;
  const amounts = points.map(({ amount }) => amount);
  const [low, high] = [Math.min(...amounts), Math.max(...amounts)];
  const x = (at: number) => PAD + ((at - first.at) / (now - first.at || 1)) * (WIDTH - 2 * PAD);
  const y = (amount: number) =>
    high === low ? HEIGHT / 2 : PAD + ((high - amount) / (high - low)) * (HEIGHT - 2 * PAD);
  const steps = (part: PricePoint[]) =>
    part
      .map(({ at, amount }, index) =>
        index === 0 ? `M${x(at)},${y(amount)}` : `H${x(at)}V${y(amount)}`,
      )
      .join("");
  const area = (part: PricePoint[]) => `${steps(part)}V${HEIGHT}H${x(part[0]?.at ?? first.at)}Z`;
  const follow = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const share = ((event.clientX - box.left) / box.width) * WIDTH;
    const inside = Math.min(1, Math.max(0, (share - PAD) / (WIDTH - 2 * PAD)));
    setMoment(first.at + inside * (now - first.at));
  };

  const date = (at: number) => format.dateTime(new Date(at), { dateStyle: "medium" });
  const value = moment === undefined ? undefined : valueAt(parts, moment);
  const text = (amount: number | undefined) =>
    (amount !== undefined && money(String(amount), currency)) || t("noPrice");
  return (
    <figure className="mt-4">
      <figcaption className="flex flex-wrap justify-between gap-x-4 text-sm text-muted">
        <span>
          {moment === undefined
            ? t("range", { low: text(low), high: text(high) })
            : t("reading", { date: date(moment), amount: text(value) })}
        </span>
      </figcaption>
      {/* Time runs from left to right in every language. */}
      <div dir="ltr">
        <svg
          viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
          className={cn("mt-2 w-full touch-pan-y", isDown ? "text-danger" : "text-good")}
          role="img"
          aria-label={t(label, {
            from: date(first.at),
            low: text(low),
            high: text(high),
            now: text(points.at(-1)?.amount),
          })}
          onPointerMove={follow}
          onPointerDown={follow}
          onPointerLeave={() => setMoment(undefined)}
        >
          <linearGradient id={shade} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="currentColor" stopOpacity={0.28} />
            <stop offset="1" stopColor="currentColor" stopOpacity={0} />
          </linearGradient>
          <line x1={PAD} x2={WIDTH - PAD} y1={HEIGHT - 1} y2={HEIGHT - 1} className="stroke-line" />
          {parts.map((part) => (
            <g key={part[0]?.at}>
              <path d={area(part)} fill={`url(#${shade})`} />
              <path
                d={steps(part)}
                fill="none"
                className="stroke-current"
                strokeWidth={2.5}
                strokeLinejoin="round"
              />
            </g>
          ))}
          {moment !== undefined && (
            <>
              <line x1={x(moment)} x2={x(moment)} y1={0} y2={HEIGHT} className="stroke-control" />
              {value !== undefined && (
                <circle
                  cx={x(moment)}
                  cy={y(value)}
                  r={6}
                  className="fill-current stroke-surface"
                  strokeWidth={2}
                />
              )}
            </>
          )}
        </svg>
        <div className="flex justify-between text-xs text-muted">
          <bdi>{date(first.at)}</bdi>
          <bdi>{date(now)}</bdi>
        </div>
      </div>
    </figure>
  );
}
