"use client";

import { CircleQuestionMark } from "lucide-react";
import { useTranslations } from "next-intl";
import { Badge, type Tone } from "@/components/ui/badge";
import { Delta } from "@/components/ui/delta";
import { useMoney } from "@/features/cards/describe";
import type { CardPrices, GradedPriceRow, GradePrice } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { Population } from "./population";
import { isGainShown, toneOf } from "./gain";

/** What a grade sells for, and below it what that leaves against selling raw. */
export function GradeValue({
  grade,
  currency,
  hasAmount = false,
  className,
}: {
  grade: GradePrice | undefined;
  currency: string;
  /** Also the gain in money, where there is room. */
  hasAmount?: boolean;
  className?: string;
}) {
  const t = useTranslations("gradedPrices");
  const money = useMoney();
  if (!grade?.value) return <span className="text-muted">–</span>;
  const { value, rate, versus_raw } = grade;
  const isUnsure = toneOf(grade) === "unsure";
  return (
    <span className={cn("inline-block", className)}>
      <bdi className="block font-medium">{money(value, currency)}</bdi>
      {isGainShown(grade) && (
        <span className="block text-xs">
          <span className="sr-only">{t("afterCosts")}: </span>
          <Delta
            {...(hasAmount && { amount: Number(versus_raw) })}
            fraction={rate === null ? undefined : Number(rate)}
            currency={currency}
            isUnsure={isUnsure}
          />
        </span>
      )}
      {isUnsure && !isGainShown(grade) && (
        <span className="flex items-center gap-1 text-xs text-muted" title={t("unsureHint")}>
          <CircleQuestionMark size={12} aria-hidden="true" className="shrink-0" />
          {t("unsure")}
        </span>
      )}
    </span>
  );
}

const states: Record<GradedPriceRow["state"], Tone> = {
  pays_at_9: "good",
  pays_at_10: "accent",
  may_pay: "warn",
  does_not_pay: "neutral",
  unknown: "neutral",
};

/** Whether grading pays, in two or three words. */
export function GradingState({
  state,
  company,
}: {
  state: GradedPriceRow["state"];
  company: string;
}) {
  const t = useTranslations("gradedPrices");
  if (state === "unknown") {
    return <span className="text-xs text-muted">{t("short_unknown")}</span>;
  }
  return <Badge tone={states[state]}>{t(`short_${state}`, { company })}</Badge>;
}

const dots = ["bg-grade-raw", "bg-grade-nine", "bg-grade-ten"];

/** RAW, 9 and 10 side by side, for a tile. */
export function PriceTrio({
  prices,
  population,
  hasDetails = false,
  className,
}: {
  prices: Pick<CardPrices, "raw_value" | "currency" | "company" | "prices">;
  /** How many copies were graded in all. */
  population?: number | null | undefined;
  /** Also the gain in money, and how many sales and graded copies there are. */
  hasDetails?: boolean;
  className?: string;
}) {
  const t = useTranslations("gradedPrices");
  const money = useMoney();
  const [ten, nine] = prices.prices;
  const { company, currency, raw_value } = prices;
  const columns = [
    {
      name: t("raw"),
      value: <bdi className="font-medium">{money(raw_value, currency) ?? "–"}</bdi>,
      sales: undefined,
      count: population,
      of: "total" as const,
    },
    ...[nine, ten].map((grade, index) => ({
      name: `${company} ${9 + index}`,
      value: <GradeValue grade={grade} currency={currency} hasAmount={hasDetails} />,
      sales: grade?.sales,
      count: grade?.population,
      of: "grade" as const,
    })),
  ];
  return (
    <dl className={cn("grid grid-cols-3 gap-2 text-sm", className)}>
      {columns.map(({ name, value, sales, count, of }, index) => (
        <div key={name} className="min-w-0">
          <dt className="flex items-center gap-1 text-2xs whitespace-nowrap text-muted">
            <span aria-hidden="true" className={cn("size-1.5 rounded-xs", dots[index])} />
            <bdi>{name}</bdi>
          </dt>
          <dd className="wrap-anywhere">{value}</dd>
          {hasDetails && Boolean(sales || typeof count === "number") && (
            <dd className="flex flex-wrap gap-x-2 text-2xs text-muted">
              {Boolean(sales) && <span>{t("sales", { count: sales ?? 0 })}</span>}
              {typeof count === "number" && <Population count={count} of={of} isPlain />}
            </dd>
          )}
        </div>
      ))}
    </dl>
  );
}
