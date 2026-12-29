"use client";

import { useFormatter, useTranslations } from "next-intl";
import {
  useCallback,
  useId,
  useState,
  useSyncExternalStore,
  type KeyboardEvent,
  type PointerEvent,
  type ReactNode,
} from "react";
import { cn } from "@/lib/cn";
import { readings, type PricePoint, type Series, type SeriesTone } from "./points";
import { dayTicks, domainOf, niceTicks } from "./scale";

/** Something that happened, as a mark on the axis of time. */
export type ChartEvent = { at: number; label: string };
/** A price to compare with, as a line across the chart. */
export type ChartLevel = { amount: number; label: string };

export const tones: Record<SeriesTone, string> = {
  raw: "text-grade-raw",
  nine: "text-grade-nine",
  ten: "text-grade-ten",
  value: "text-grade-ten",
};

const TOP = 12;
const BOTTOM = 24;
const DAY = 24 * 60 * 60 * 1000;

/** The real size, so that lines and letters keep their size on a phone. */
function useSize(): [number, number, (element: HTMLElement | null) => void] {
  const [element, setElement] = useState<HTMLElement | null>(null);
  const subscribe = useCallback(
    (onChange: () => void) => {
      if (!element) return () => {};
      const observer = new ResizeObserver(onChange);
      observer.observe(element);
      return () => observer.disconnect();
    },
    [element],
  );
  const width = useSyncExternalStore(
    subscribe,
    () => element?.clientWidth || 600,
    () => 600,
  );
  const height = useSyncExternalStore(
    subscribe,
    () => element?.clientHeight || 240,
    () => 240,
  );
  return [width, height, setElement];
}

/**
 * Values over time, for every chart of the application. The amounts are on the right, as on a
 * trading screen, and time runs from left to right in every language. A pointer, a finger or
 * the arrow keys read a moment.
 */
export function TimeChart({
  series,
  start,
  end,
  label,
  text,
  axisText = text,
  className = "h-60",
  events = [],
  levels = [],
}: {
  series: readonly Series[];
  start: number;
  end: number;
  /** What a reader hears instead of the picture. */
  label: string;
  text: (amount: number) => string;
  /** Shorter, for the axis. */
  axisText?: (amount: number) => string;
  /** The height, also as one that follows its surroundings. */
  className?: string;
  events?: readonly ChartEvent[];
  levels?: readonly ChartLevel[];
}) {
  const t = useTranslations("chart");
  const format = useFormatter();
  const id = useId();
  const [width, height, measure] = useSize();
  const [moment, setMoment] = useState<number>();
  const points = series.flatMap(({ parts }) => parts.flat());
  if (points.length === 0) return null;

  const [low, high] = domainOf(points.map(({ amount }) => amount));
  // A level far away would press the line flat, so it is only named when it fits.
  const near = levels.filter(({ amount }) => amount >= low && amount <= high);
  const ticks = niceTicks(low, high, height > 180 ? 4 : 3);
  const side = Math.max(...ticks.map((tick) => axisText(tick).length)) * 6.6 + 12;
  const plot = Math.max(width - side, 60);
  const inset = 8;
  const x = (at: number) =>
    inset + (end === start ? 1 : (at - start) / (end - start)) * (plot - 2 * inset);
  const y = (amount: number) =>
    TOP + ((high - amount) / (high - low)) * (height - TOP - BOTTOM);
  const isLong = end - start > 330 * DAY;
  const date = (at: number) =>
    format.dateTime(new Date(at), { dateStyle: "medium", timeZone: "UTC" });
  const shortDate = (at: number) =>
    format.dateTime(
      new Date(at),
      isLong
        ? { month: "short", year: "2-digit", timeZone: "UTC" }
        : { month: "short", day: "numeric", timeZone: "UTC" },
    );

  const follow = (event: PointerEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const share = (event.clientX - box.left - inset) / (plot - 2 * inset);
    setMoment(start + Math.min(1, Math.max(0, share)) * (end - start));
  };
  const onKeyDown = (event: KeyboardEvent) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (event.key === "Escape") setMoment(undefined);
    if (!step) return;
    event.preventDefault();
    const moments = [...new Set(points.map(({ at }) => at))].toSorted((one, other) => one - other);
    const next =
      moment === undefined
        ? moments.at(-1)
        : step > 0
          ? moments.find((at) => at > moment)
          : moments.findLast((at) => at < moment);
    if (next !== undefined) setMoment(next);
  };

  const shown = moment === undefined ? [] : readings(series, moment);
  const [reading] = shown;
  const readAt = reading?.point.at;
  const isRight = readAt !== undefined && x(readAt) > plot / 2;
  return (
    <div ref={measure} dir="ltr" className={cn("relative min-w-0", className)}>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        width={width}
        height={height}
        role="img"
        aria-label={label}
        aria-describedby={`${id}-reading`}
        tabIndex={0}
        className="absolute inset-0 touch-pan-y rounded-md"
        onPointerMove={follow}
        onPointerDown={follow}
        onPointerLeave={() => setMoment(undefined)}
        onKeyDown={onKeyDown}
        onBlur={() => setMoment(undefined)}
      >
        {ticks.map((tick) => (
          <g key={tick}>
            <line x1={0} x2={plot} y1={y(tick)} y2={y(tick)} className="stroke-line" />
            <text x={plot + 8} y={y(tick)} dy="0.32em" className="fill-muted text-2xs">
              {axisText(tick)}
            </text>
          </g>
        ))}
        {dayTicks(start, end, Math.max(2, Math.floor(plot / 90))).map((at) => (
          <text
            key={at}
            x={x(at)}
            y={height - 6}
            textAnchor="middle"
            className="fill-muted text-2xs"
          >
            {shortDate(at)}
          </text>
        ))}
        {near.map((level) => (
          <g key={level.label}>
            <line
              x1={0}
              x2={plot}
              y1={y(level.amount)}
              y2={y(level.amount)}
              className="stroke-ink"
              strokeDasharray="5 4"
            />
            <text x={4} y={y(level.amount) - 5} className="fill-ink text-2xs">
              {level.label}
            </text>
          </g>
        ))}
        {/* The first series is the leading one, so it lies on top. */}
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
                      isHollow={point.isUnusual}
                      isActive={point === reading?.point}
                    />
                  ))
              : one.parts.map((part) => (
                  <Steps
                    key={part[0]?.at}
                    part={part}
                    x={x}
                    y={y}
                  />
                ))}
          </g>
        ))}
        {events
          .filter(({ at }) => at >= start && at <= end)
          .map((event) => (
            <g key={event.label}>
              <line
                x1={x(event.at)}
                x2={x(event.at)}
                y1={TOP + 14}
                y2={height - BOTTOM}
                className="stroke-muted"
                strokeDasharray="2 3"
              />
              <text
                x={x(event.at)}
                y={TOP + 8}
                textAnchor={x(event.at) > plot * 0.75 ? "end" : "start"}
                className="fill-muted text-2xs"
              >
                {event.label}
              </text>
            </g>
          ))}
        {readAt !== undefined && (
          <line
            x1={x(readAt)}
            x2={x(readAt)}
            y1={TOP}
            y2={height - BOTTOM}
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
      {reading && (
        <div
          className="pointer-events-none absolute top-2 z-10 overlay px-2.5 py-1.5 text-xs"
          style={
            isRight
              ? { right: width - x(reading.point.at) + 10 }
              : { left: x(reading.point.at) + 10 }
          }
        >
          <span className="block text-muted">{date(reading.point.at)}</span>
          {shown.map(({ series: one, point }) => (
            <span key={one.name} className="flex items-center gap-1.5">
              <svg viewBox="0 0 12 12" className={cn("size-3", tones[one.tone])} aria-hidden="true">
                <Mark tone={one.tone} x={6} y={6} isHollow={point.isUnusual} />
              </svg>
              <bdi className="font-semibold">{text(point.amount)}</bdi>
              <bdi className="text-muted">{one.name}</bdi>
            </span>
          ))}
          {reading.point.isUnusual && <span className="block">{t("unusual")}</span>}
        </div>
      )}
      <span id={`${id}-reading`} aria-live="polite" className="sr-only">
        {reading
          ? [
              date(reading.point.at),
              ...shown.map((one) => `${one.series.name} ${text(one.point.amount)}`),
            ].join(", ")
          : t("keys")}
      </span>
    </div>
  );
}

function Steps({
  part,
  x,
  y,
}: {
  part: PricePoint[];
  x: (at: number) => number;
  y: (amount: number) => number;
}) {
  const [first] = part;
  if (!first) return null;
  if (part.length === 1) {
    return <circle cx={x(first.at)} cy={y(first.amount)} r={4} className="fill-current" />;
  }
  const line = part
    .map(({ at, amount }, index) =>
      index === 0 ? `M${x(at)},${y(amount)}` : `H${x(at)}V${y(amount)}`,
    )
    .join("");
  return (
    <path
      d={line}
      fill="none"
      className="stroke-current"
      strokeWidth={2}
      strokeLinejoin="round"
    />
  );
}

/** A circle, and a diamond for a 9: the shape says what the colour says. */
function Mark({
  tone,
  x,
  y,
  isActive = false,
  isHollow = false,
}: {
  tone: SeriesTone;
  x: number;
  y: number;
  isActive?: boolean;
  isHollow?: boolean | undefined;
}) {
  const size = isActive ? 6 : 4;
  const look = {
    className: isHollow ? "fill-surface stroke-current" : "fill-current stroke-surface",
    strokeWidth: isHollow ? 2 : 1.5,
  };
  return tone === "nine" ? (
    <path
      d={`M${x},${y - size - 1}l${size + 1},${size + 1}l${-size - 1},${size + 1}l${-size - 1},${-size - 1}Z`}
      {...look}
    />
  ) : (
    <circle cx={x} cy={y} r={size} {...look} />
  );
}

/** Which colour and shape is which. One series has its name in the heading. */
export function Legend({ series }: { series: readonly Series[] }) {
  if (series.length < 2) return null;
  return (
    <ul className="flex flex-wrap gap-x-4 text-xs text-muted">
      {series.map(({ name, tone }) => (
        <li key={name} className="flex items-center gap-1.5">
          <svg viewBox="0 0 12 12" className={cn("size-3", tones[tone])} aria-hidden="true">
            <Mark tone={tone} x={6} y={6} />
          </svg>
          <bdi>{name}</bdi>
        </li>
      ))}
    </ul>
  );
}

/** Where a chart would be, when there is nothing to draw. */
export function NoChart({ children }: { children: ReactNode }) {
  return (
    <p className="grid min-h-40 place-content-center rounded-lg border border-dashed border-control/60 px-6 py-8 text-center text-sm text-balance text-muted">
      {children}
    </p>
  );
}
