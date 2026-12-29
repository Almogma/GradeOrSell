"use client";

import { CircleQuestionMark } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { useMoney } from "@/features/cards/describe";
import type { CardPrices, GradePrice } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { gains, isGainShown, toneOf, usePercent } from "./comparison";
import { Population } from "./population";

/** One line for the copy as it is, and one for each top grade that has a price. */
export function TilePrices({
  prices,
  label,
  value,
}: {
  prices: CardPrices | undefined;
  /** What the copy is, for what cannot be graded. */
  label: string;
  value: string | undefined;
}) {
  const t = useTranslations("gradedPrices");
  const money = useMoney();
  const [ten, nine] = prices?.prices ?? [];
  const raw = prices ? (money(prices.raw_value, prices.currency) ?? value) : value;
  return (
    <dl className="grid gap-1.5">
      <Line label={<bdi>{prices ? t("raw") : label}</bdi>}>
        {raw ? <bdi>{raw}</bdi> : <span className="text-muted">{t("none")}</span>}
      </Line>
      {prices && nine && <GradeLine grade={nine} of={prices} />}
      {prices && ten && <GradeLine grade={ten} of={prices} isLead />}
    </dl>
  );
}

function GradeLine({
  grade,
  of: { company, currency },
  isLead = false,
}: {
  grade: GradePrice;
  of: CardPrices;
  isLead?: boolean;
}) {
  const t = useTranslations("gradedPrices");
  const money = useMoney();
  const percent = usePercent({ isSigned: true });
  const tone = toneOf(grade);
  const { value, rate } = grade;
  return (
    <Line
      label={<bdi>{`${company} ${grade.grade}`}</bdi>}
      note={<Population count={grade.population} of="grade" isShort />}
      isLead={isLead}
    >
      {value ? (
        <bdi className={cn(isLead && tone === "good" && "gilded")}>{money(value, currency)}</bdi>
      ) : (
        <span className="text-muted">{t("none")}</span>
      )}
      {rate !== null && isGainShown(grade) && (
        <span
          className={cn(
            "flex items-center justify-end gap-1 text-base leading-tight font-semibold",
            gains[tone],
          )}
        >
          <span className="sr-only">{t("afterCosts")}: </span>
          <bdi>{percent(rate)}</bdi>
        </span>
      )}
      {tone === "unsure" && (
        <span className="flex items-center justify-end gap-1 text-sm text-muted">
          <CircleQuestionMark size={13} aria-hidden="true" className="shrink-0" />
          {t("unsure")}
        </span>
      )}
    </Line>
  );
}

function Line({
  label,
  note,
  isLead = false,
  children,
}: {
  label: ReactNode;
  note?: ReactNode;
  isLead?: boolean;
  children: ReactNode;
}) {
  return (
    <div className="grid min-w-0 grid-cols-[auto_minmax(0,1fr)] items-baseline gap-x-1.5">
      <dt
        className={cn(
          "text-sm sm:text-base sm:tracking-wide",
          isLead ? "text-(--gold)" : "text-muted",
        )}
      >
        {label}
      </dt>
      <dd
        className={cn(
          "text-end",
          note && "row-span-2",
          isLead ? "font-semibold sm:text-2xl" : "sm:text-xl",
        )}
      >
        {children}
      </dd>
      {note && (
        <dd className="col-start-1 row-start-2 text-xs whitespace-nowrap sm:text-sm text-muted">
          {note}
        </dd>
      )}
    </div>
  );
}
