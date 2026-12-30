"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { ConfidenceBadge } from "@/components/ui/confidence-badge";
import { Delta } from "@/components/ui/delta";
import { Hint } from "@/components/ui/hint";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { cardPrice } from "@/features/cards/queries";
import { cardWorth } from "@/features/graded-sales/queries";
import { Attribution } from "@/features/graded-sales/sources";
import { cardGrading } from "@/features/grading/queries";
import { cn } from "@/lib/cn";
import { NetBars } from "./net-bars";
import { options, type Option } from "./rules";

const dots = { raw: "bg-grade-raw", nine: "bg-grade-nine", ten: "bg-grade-ten" };

/** RAW, a 9 and a 10 of one card, line by line in the same order, with what each one leaves. */
export function ValuationPanel({ cardId }: { cardId: string }) {
  const t = useTranslations("valuation");
  const format = useFormatter();
  const worth = useQuery(cardWorth(cardId));
  const grading = useQuery(cardGrading(cardId));
  const price = useQuery(cardPrice(cardId));
  const error = worth.error ?? grading.error ?? price.error;
  if (error) return <ErrorNotice error={error} />;
  if (!worth.data || !grading.data || !price.data) return <Skeleton className="h-80" />;

  const { price: row, shares } = worth.data;
  const { currency } = row;
  const money = (amount: number) => format.number(amount, { style: "currency", currency });
  const all = options(row);
  const paid =
    grading.data.scenario.currency === currency && grading.data.acquisition_cost !== null
      ? Number(grading.data.acquisition_cost)
      : null;
  const rawSales = grading.data.sales.find(
    (sale) => sale.grading_company === null && sale.condition === "near_mint",
  );
  const { product, sold, analysis } = price.data;
  /** The value is already of the sales. Then the market price is what stands beside it. */
  const isBySales = product?.amount != null && product.value !== product.amount;
  const other = isBySales
    ? { amount: product.amount, currency: product.currency }
    : { amount: sold?.value, currency: sold?.currency };
  const isAboveSales = analysis?.confidence.doubts.includes("above_sales");
  const day = (date: string) =>
    format.dateTime(new Date(date), {
      day: "numeric",
      month: "short",
      year: "2-digit",
      timeZone: "UTC",
    });
  const percent = (fraction: string) =>
    format.number(Number(fraction), { style: "percent", maximumFractionDigits: 0 });

  /** A net amount, or why there is none. No data is never shown as a loss. */
  const net = ({ net: amount, isDoubtful }: Option, show: (amount: number) => ReactNode) =>
    amount !== null ? show(amount) : <Missing>{t(isDoubtful ? "doubtful" : "missing")}</Missing>;
  const missing = <Missing>{t("missing")}</Missing>;

  const lines: {
    name: string;
    hint?: string;
    strong?: boolean;
    cell: (one: Option) => ReactNode;
  }[] = [
    {
      name: t("value"),
      hint: t("valueHint"),
      strong: true,
      cell: ({ gross, grade }) =>
        gross !== null ? (
          <>
            <bdi className="text-base font-semibold sm:text-2xl">{money(gross)}</bdi>
            {!grade && isAboveSales && other.amount && other.currency && (
              <span className="block text-xs text-warn">
                {t(isBySales ? "marketPrice" : "soldFor", {
                  amount: format.number(Number(other.amount), {
                    style: "currency",
                    currency: other.currency,
                  }),
                })}
              </span>
            )}
          </>
        ) : grade?.low ? (
          <span className="text-muted">
            <bdi>
              {money(Number(grade.low))}
              {grade.high !== grade.low && `–${money(Number(grade.high))}`}
            </bdi>
          </span>
        ) : (
          missing
        ),
    },
    {
      name: t("net"),
      hint: t("netHint"),
      cell: (one) => net(one, (amount) => <bdi className="font-medium">{money(amount)}</bdi>),
    },
    {
      name: t("versusRaw"),
      hint: t("versusRawHint"),
      cell: (one) =>
        one.grade === null ? (
          <span className="text-muted">{t("baseline")}</span>
        ) : (
          net(one, () => (
            <Delta
              amount={Number(one.grade?.versus_raw)}
              fraction={one.grade?.rate == null ? undefined : Number(one.grade.rate)}
              currency={currency}
              isUnsure={Boolean(one.grade?.confidence?.doubts.length)}
            />
          ))
        ),
    },
    ...(paid === null
      ? []
      : [
          {
            name: t("profit"),
            hint: t("profitHint", { paid: money(paid) }),
            cell: (one: Option) =>
              net(one, (amount) => <Delta amount={amount - paid} currency={currency} />),
          },
        ]),
    {
      name: t("sales"),
      hint: t("salesHint"),
      cell: ({ grade }) => {
        const count = grade ? grade.sales : (rawSales?.recent ?? sold?.sales);
        const days = grade ? grade.days : rawSales ? null : sold?.days;
        return count ? (
          <>
            {format.number(count)}
            {days ? (
              <span className="text-muted max-sm:hidden"> {t("inDays", { days })}</span>
            ) : null}
          </>
        ) : (
          <span className="text-muted">{grade ? t("none") : t("estimateOnly")}</span>
        );
      },
    },
    {
      name: t("latest"),
      cell: ({ grade }) => {
        const newest = grade ? grade.newest : rawSales?.newest;
        return newest ? day(newest) : <Missing>–</Missing>;
      },
    },
    {
      name: t("confidence"),
      cell: ({ grade }) => {
        const confidence = grade ? grade.confidence : price.data.analysis?.confidence;
        return confidence ? <ConfidenceBadge confidence={confidence} /> : <Missing>–</Missing>;
      },
    },
    {
      name: t("population"),
      hint: t("populationHint"),
      cell: ({ grade, tone }) => {
        const count = grade ? grade.population : row.population;
        const share = tone === "ten" ? shares?.ten : tone === "nine" ? shares?.nine : undefined;
        if (count === null || count === undefined) return missing;
        return (
          <>
            {format.number(count)}
            {grade ? (
              share !== undefined && <span className="text-muted"> · {percent(share)}</span>
            ) : (
              <span className="text-muted"> {t("allGrades")}</span>
            )}
          </>
        );
      },
    },
  ];
  return (
    <Panel title={t("title")} flush>
      <div className="grid 3xl:grid-cols-[minmax(0,1fr)_24rem]">
        <table aria-label={t("caption")} className="w-full table-fixed text-sm">
          <thead>
            <tr className="border-y border-line bg-raised/50 text-start">
              <th scope="col" className="w-[25%] px-4 py-2 max-sm:pe-1 sm:w-[27%]">
                <span className="sr-only">{t("measure")}</span>
              </th>
              {all.map(({ name, tone }) => (
                <th
                  key={name}
                  scope="col"
                  className="px-2 py-2 text-start font-semibold last:pe-4 max-sm:px-1.5"
                >
                  <span className="flex items-center gap-1.5">
                    <span aria-hidden="true" className={cn("size-2 rounded-xs", dots[tone])} />
                    <bdi>{name}</bdi>
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {lines.map(({ name, hint, strong, cell }) => (
              <tr key={name} className="border-b border-line align-baseline last:border-0">
                <th
                  scope="row"
                  className={cn(
                    "px-4 text-start font-normal text-muted max-sm:pe-1 max-sm:text-xs",
                    strong ? "py-3" : "py-2",
                  )}
                >
                  {name}{" "}
                  {hint && (
                    <span className="max-sm:hidden">
                      <Hint label={t("explain", { name })}>{hint}</Hint>
                    </span>
                  )}
                </th>
                {all.map((one) => (
                  <td
                    key={one.name}
                    className={cn(
                      "px-2 last:pe-4 max-sm:px-1.5 max-sm:text-sm",
                      strong ? "py-3" : "py-2",
                    )}
                  >
                    {cell(one)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <div className="min-w-0 border-line px-4 py-4 border-t 3xl:border-s">
          <NetBars options={all} money={money} />
        </div>
      </div>
      <div className="px-4 empty:hidden">
        <Attribution keys={row.prices.map(({ source }) => source)} />
      </div>
    </Panel>
  );
}

const Missing = ({ children }: { children: ReactNode }) => (
  <span className="text-muted">{children}</span>
);
