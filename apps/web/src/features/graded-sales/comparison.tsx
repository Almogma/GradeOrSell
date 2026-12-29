"use client";

import { ArrowDownRight, ArrowUpRight, CircleQuestionMark } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { useMoney } from "@/features/cards/describe";
import { useSignedMoney } from "@/features/grading/result";
import type { GradePrice, GradedPriceRow, WorthRow } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { Population } from "./population";

type Shares = WorthRow["shares"];
type Size = "small" | "large";
type Tone = "good" | "bad" | "unsure" | "none";

const tiles: Record<Tone, string> = {
  good: "border-good/40 bg-good-soft",
  bad: "border-line bg-surface",
  unsure: "border-dashed border-control bg-surface",
  none: "border-line bg-surface",
};

/** Green only for a gain that can be relied on. */
export const gains: Record<Tone, string> = {
  good: "text-good",
  bad: "text-danger",
  unsure: "text-muted",
  none: "text-muted",
};

/** Selling raw beside a 9 and a 10, with what each grade leaves in percent and in money. */
export function Comparison({
  price,
  shares = null,
  size = "small",
}: {
  price: GradedPriceRow;
  shares?: Shares;
  size?: Size;
}) {
  const t = useTranslations("gradedPrices");
  const money = useMoney();
  const isLarge = size === "large";
  const [ten, nine] = price.prices;
  const raw = money(price.raw_value, price.currency);
  const rawNet = money(price.raw_net, price.currency);
  return (
    <dl className={cn("grid", isLarge ? "gap-3 sm:grid-cols-3" : "grid-cols-3 gap-2")}>
      <Tile
        tone="none"
        size={size}
        // It has less to say than the grades beside it.
        className={isLarge && "sm:content-center"}
        label={t("raw")}
        amount={raw && <bdi>{raw}</bdi>}
      >
        {isLarge
          ? rawNet && (
              <dd className="text-sm text-muted">
                {t.rich("rawLeaves", { amount: () => <bdi>{rawNet}</bdi> })}
              </dd>
            )
          : price.copies > 1 && (
              <dd className="text-xs text-muted">{t("copies", { count: price.copies })}</dd>
            )}
        {typeof price.population === "number" && (
          <dd className={cn("text-muted", isLarge ? "text-sm" : "text-xs")}>
            <Population count={price.population} of="total" />
          </dd>
        )}
      </Tile>
      {nine && <GradeTile grade={nine} row={price} share={shares?.nine} size={size} />}
      {ten && <GradeTile grade={ten} row={price} share={shares?.ten} size={size} isTop />}
    </dl>
  );
}

export function toneOf({ versus_raw, confidence }: GradePrice): Tone {
  if (versus_raw === null) return "none";
  if (confidence?.doubts.length) return "unsure";
  return Number(versus_raw) > 0 ? "good" : "bad";
}

/** Whether to say what a grade leaves. A gain at a doubtful price would only raise hopes. */
export const isGainShown = (grade: GradePrice) =>
  grade.versus_raw !== null && !(toneOf(grade) === "unsure" && Number(grade.versus_raw) > 0);

function GradeTile({
  grade,
  row,
  share,
  size,
  isTop = false,
}: {
  grade: GradePrice;
  row: GradedPriceRow;
  share: string | undefined;
  size: Size;
  isTop?: boolean;
}) {
  const t = useTranslations("gradedPrices");
  const doubt = useTranslations("confidence");
  const money = useMoney();
  const isLarge = size === "large";
  const { value, low, high } = grade;
  const doubts = grade.confidence?.doubts ?? [];
  const [least, most] = [money(low, row.currency), money(high, row.currency)];
  const range = least && (low === high ? least : `${least}–${most}`);
  return (
    <Tile
      tone={toneOf(grade)}
      size={size}
      label={<bdi>{`${row.company} ${grade.grade}`}</bdi>}
      amount={
        value ? (
          <bdi className={cn(isLarge && isTop && toneOf(grade) === "good" && "gilded")}>
            {money(value, row.currency)}
          </bdi>
        ) : undefined
      }
      side={<Gain grade={grade} currency={row.currency} size={size} />}
    >
      {!value && range && (
        <dd className={cn("text-muted", isLarge ? "text-sm" : "text-xs")}>
          <bdi>{range}</bdi>
        </dd>
      )}
      {doubts.length > 0 && (
        <dd className={cn("flex gap-1 font-semibold", isLarge ? "text-sm" : "text-xs")}>
          <CircleQuestionMark size={14} className="mt-0.5 shrink-0" aria-hidden="true" />
          <span className="min-w-0">
            {isLarge
              ? t("notSure", { why: doubts.map((one) => doubt(one)).join(", ") })
              : t("unsure")}
          </span>
        </dd>
      )}
      <dd className={cn("font-semibold", isLarge ? "text-sm" : "text-xs")}>
        <Population count={grade.population} of="grade" />
      </dd>
      {share !== undefined && <Share share={share} grade={grade.grade} size={size} />}
      {(isLarge || share === undefined) && <Sales grade={grade} size={size} />}
    </Tile>
  );
}

function Tile({
  tone,
  size,
  label,
  amount,
  side,
  className,
  children,
}: {
  tone: Tone;
  size: Size;
  label: ReactNode;
  amount: ReactNode;
  side?: ReactNode;
  className?: string | false;
  children?: ReactNode;
}) {
  const t = useTranslations("gradedPrices");
  const isLarge = size === "large";
  return (
    <div
      className={cn(
        "min-w-0 border",
        tiles[tone],
        isLarge
          ? // On a phone the price and what it leaves share a line, so that all three fit.
            "grid grid-cols-[1fr_auto] content-start gap-x-4 gap-y-1 rounded-xl p-4 *:col-span-full sm:p-5"
          : "grid content-start gap-0.5 rounded-lg px-2.5 py-2",
        className,
      )}
    >
      <dt className={cn("font-semibold", isLarge ? "text-base" : "text-xs text-muted")}>{label}</dt>
      <dd
        className={cn(
          "break-words",
          isLarge && "col-span-1! sm:col-span-full!",
          amount
            ? cn("font-semibold", isLarge ? "text-3xl" : "text-base sm:text-lg")
            : cn("text-muted", isLarge ? "py-1 text-lg" : "text-sm"),
        )}
      >
        {amount ?? t("none")}
      </dd>
      {side}
      {children}
    </div>
  );
}

/** The arrow says the same as the colour. */
function Gain({ grade, currency, size }: { grade: GradePrice; currency: string; size: Size }) {
  const t = useTranslations("gradedPrices");
  const signed = useSignedMoney(currency);
  const percent = usePercent({ isSigned: true });
  const { versus_raw, rate } = grade;
  if (versus_raw === null || !isGainShown(grade)) return null;
  const isGain = Number(versus_raw) > 0;
  const isLarge = size === "large";
  const Arrow = isGain ? ArrowUpRight : ArrowDownRight;
  const tone = toneOf(grade);
  return (
    <dd
      className={cn(
        isLarge
          ? "col-span-1! grid justify-items-end sm:col-span-full! sm:flex sm:flex-wrap sm:items-baseline sm:gap-x-2"
          : "text-xs sm:flex sm:flex-wrap sm:items-baseline sm:gap-x-1.5 sm:text-sm",
        gains[tone],
      )}
    >
      <span className="sr-only">{t("afterCosts")}: </span>
      {rate !== null && (
        <span
          className={cn(
            "inline-flex items-center gap-0.5",
            isLarge ? "font-semibold text-lg" : "text-sm font-semibold sm:text-base",
          )}
        >
          <Arrow size={isLarge ? 22 : 15} aria-hidden="true" className="shrink-0" />
          <bdi>{percent(rate)}</bdi>
        </span>
      )}{" "}
      <bdi className={cn("block break-words", isLarge && "text-base font-semibold")}>
        {signed(versus_raw)}
      </bdi>
    </dd>
  );
}

/** How often this grade was given. The bar is of all copies that were graded. */
function Share({ share, grade, size }: { share: string; grade: string; size: Size }) {
  const t = useTranslations("gradedPrices");
  const percent = usePercent();
  return (
    <dd className={cn("text-muted", size === "large" ? "mt-2 text-sm" : "text-xs")}>
      {t.rich("share", { grade, share: () => <bdi>{percent(share)}</bdi> })}
      <span className="mt-1 block h-1.5 overflow-hidden rounded-full bg-line" aria-hidden="true">
        <span
          className="block h-full rounded-full bg-muted"
          style={{ width: `${Number(share) * 100}%` }}
        />
      </span>
    </dd>
  );
}

function Sales({ grade: { sales, days, newest }, size }: { grade: GradePrice; size: Size }) {
  const t = useTranslations("gradedPrices");
  const format = useFormatter();
  if (sales === 0) return null;
  return (
    <dd className={cn("text-muted", size === "large" ? "text-sm" : "text-xs")}>
      {newest
        ? t("salesUntil", {
            count: sales,
            date: format.dateTime(new Date(newest), { day: "numeric", month: "short" }),
          })
        : t("salesIn", { count: sales, days: days ?? 0 })}
    </dd>
  );
}

export function usePercent({ isSigned = false } = {}) {
  const format = useFormatter();
  return (fraction: string) =>
    format.number(Number(fraction), {
      style: "percent",
      maximumFractionDigits: 0,
      ...(isSigned && { signDisplay: "exceptZero" as const }),
    });
}
