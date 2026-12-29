"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useId, useState, useSyncExternalStore, type PointerEvent } from "react";
import { cn } from "@/lib/cn";
import type { PricePoint } from "@/features/cards/price-history";
import { readings, type Series } from "./series";

const HEIGHT = 230;
const PAD = 10;

/** Tested apart from each other and against the velvet, also for colour-blind readers. */
export const tones: Record<Series["tone"], string> = {
  gold: "text-[#c0923a]",
  blue: "text-[#5b8fd0]",
};

/** The real width, so that lines and marks keep their size on a phone. */
function useWidth(): [number, (element: HTMLElement | null) => void] {
  const [element, setElement] = useState<HTMLElement | null>(null);
  const width = useSyncExternalStore(
    (onChange) => {
      if (!element) return () => {};
      const observer = new ResizeObserver(onChange);
      observer.observe(element);
      return () => observer.disconnect();
    },
    () => element?.clientWidth || 600,
    () => 600,
  );
  return [width, setElement];
}

/** One or two series over time, between a line at the lowest and one at the highest value. */
export function MarketChart({
  series,
  start,
  now,
  label,
  text,
}: {
  series: Series[];
  start: number;
  now: number;
  label: string;
  text: (amount: number) => string;
}) {
  const t = useTranslations("market");
  const format = useFormatter();
  const shade = useId();
  const [width, measure] = useWidth();
  const [moment, setMoment] = useState<number>();
  const amounts = series.flatMap(({ parts }) => parts.flat().map(({ amount }) => amount));
  if (amounts.length === 0) return null;

  const [low, high] = [Math.min(...amounts), Math.max(...amounts)];
  const x = (at: number) =>
    PAD + (now === start ? 1 : (at - start) / (now - start)) * (width - 2 * PAD);
  const y = (amount: number) =>
    high === low ? HEIGHT / 2 : PAD + ((high - amount) / (high - low)) * (HEIGHT - 2 * PAD);
  const follow = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const share = (event.clientX - box.left - PAD) / (width - 2 * PAD);
    setMoment(start + Math.min(1, Math.max(0, share)) * (now - start));
  };
  const date = (at: number) =>
    format.dateTime(new Date(at), { dateStyle: "medium", timeZone: "UTC" });
  const shown = moment === undefined ? [] : readings(series, moment);
  const [reading] = shown;
  return (
    <figure ref={measure} className="min-w-0">
      <figcaption className="min-h-7 text-muted">
        {reading ? (
          <span className="text-ink">
            {date(reading.point.at)}
            {shown.map((one) => (
              <span key={one.series.name}>
                {" · "}
                {series.length > 1 && <bdi>{one.series.name} </bdi>}
                <bdi className="font-semibold">{text(one.point.amount)}</bdi>
              </span>
            ))}
          </span>
        ) : low === high ? (
          t("flat", { amount: text(low) })
        ) : (
          t("range", { low: text(low), high: text(high) })
        )}
      </figcaption>
      {/* Time runs from left to right in every language. */}
      <div dir="ltr">
        {high !== low && <Bound>{text(high)}</Bound>}
        <svg
          viewBox={`0 0 ${width} ${HEIGHT}`}
          className="block w-full touch-pan-y"
          role="img"
          aria-label={label}
          onPointerMove={follow}
          onPointerDown={follow}
          onPointerLeave={() => setMoment(undefined)}
        >
          <linearGradient id={shade} className={tones.gold} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="currentColor" stopOpacity={0.35} />
            <stop offset="1" stopColor="currentColor" stopOpacity={0} />
          </linearGradient>
          {[...new Set([high, low])].map((amount) => (
            <line
              key={amount}
              x1={0}
              x2={width}
              y1={y(amount)}
              y2={y(amount)}
              className="stroke-control"
              strokeDasharray="2 5"
            />
          ))}
          {/* The leading series lies on top. */}
          {series.toReversed().map((one) => (
            <g key={one.name} className={tones[one.tone]}>
              {one.look === "dots"
                ? one.parts
                    .flat()
                    .map((point, index) => (
                      <Mark
                        key={index}
                        tone={one.tone}
                        x={x(point.at)}
                        y={y(point.amount)}
                        isActive={point === reading?.point}
                      />
                    ))
                : one.parts.map((part) => (
                    <Steps
                      key={part[0]?.at}
                      part={part}
                      x={x}
                      y={y}
                      shade={one.tone === "gold" ? shade : undefined}
                    />
                  ))}
            </g>
          ))}
          {reading && (
            <line
              x1={x(reading.point.at)}
              x2={x(reading.point.at)}
              y1={0}
              y2={HEIGHT}
              className="stroke-control"
            />
          )}
          {shown.map(
            ({ series: { look, tone, name }, point }) =>
              look === "steps" && (
                <g key={name} className={tones[tone]}>
                  <Mark tone={tone} x={x(point.at)} y={y(point.amount)} isActive />
                </g>
              ),
          )}
        </svg>
        {high !== low && <Bound>{text(low)}</Bound>}
        <div className="mt-1 flex justify-between border-t border-line pt-2 text-sm text-muted">
          <bdi>{date(start)}</bdi>
          <bdi>{date(now)}</bdi>
        </div>
      </div>
    </figure>
  );
}

const Bound = ({ children }: { children: string }) => (
  <bdi aria-hidden="true" className="block text-left text-sm text-muted">
    {children}
  </bdi>
);

function Steps({
  part,
  x,
  y,
  shade,
}: {
  part: PricePoint[];
  x: (at: number) => number;
  y: (amount: number) => number;
  shade: string | undefined;
}) {
  const [first] = part;
  if (!first) return null;
  if (part.length === 1) {
    return <circle cx={x(first.at)} cy={y(first.amount)} r={5} className="fill-current" />;
  }
  const line = part
    .map(({ at, amount }, index) =>
      index === 0 ? `M${x(at)},${y(amount)}` : `H${x(at)}V${y(amount)}`,
    )
    .join("");
  return (
    <>
      {shade && <path d={`${line}V${HEIGHT}H${x(first.at)}Z`} fill={`url(#${shade})`} />}
      <path
        d={line}
        fill="none"
        className="stroke-current"
        strokeWidth={2}
        strokeLinejoin="round"
      />
    </>
  );
}

/** A circle for the leading series and a diamond for the other: the shape says what the colour says. */
function Mark({
  tone,
  x,
  y,
  isActive = false,
}: {
  tone: Series["tone"];
  x: number;
  y: number;
  isActive?: boolean;
}) {
  const size = isActive ? 8 : 5;
  const className = "fill-current stroke-surface";
  return tone === "gold" ? (
    <circle cx={x} cy={y} r={size} className={className} strokeWidth={2} />
  ) : (
    <path
      d={`M${x},${y - size - 1}l${size + 1},${size + 1}l${-size - 1},${size + 1}l${-size - 1},${-size - 1}Z`}
      className={className}
      strokeWidth={2}
    />
  );
}

/** Which colour and shape is which. */
export function Legend({ series }: { series: Series[] }) {
  if (series.length < 2) return null;
  return (
    <ul className="flex flex-wrap gap-x-5">
      {series.map(({ name, tone }) => (
        <li key={name} className="flex items-center gap-2">
          <svg viewBox="0 0 16 16" className={cn("size-4", tones[tone])} aria-hidden="true">
            <Mark tone={tone} x={8} y={8} />
          </svg>
          <bdi>{name}</bdi>
        </li>
      ))}
    </ul>
  );
}
