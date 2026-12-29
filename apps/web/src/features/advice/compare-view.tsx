"use client";

import { useQueries } from "@tanstack/react-query";
import { Check, Columns3 } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import type { ReactNode } from "react";
import { Empty } from "@/components/ui/empty";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { ConfidenceNote } from "@/features/cards/confidence";
import { printing, setLabel, useMoney } from "@/features/cards/describe";
import { CardPicture } from "@/features/cards/picture";
import { cardDetails, cardPrice } from "@/features/cards/queries";
import { useSignedMoney } from "@/features/grading/result";
import type { Card, CardAdvice, CardPrice } from "@/lib/api/client";
import { best, comparedIds } from "./comparison";
import { useReasons, Verdict } from "./describe";
import { cardAdvice } from "./queries";

type Column = { owned: Card; result: CardAdvice; price: CardPrice };
type Figure = {
  label: string;
  /** What the columns are compared by. Without it, no column is better. */
  value?: (column: Column) => string | number | null | undefined;
  isLowerBetter?: boolean;
  show: (column: Column) => ReactNode;
};

/** A few cards next to each other, with the best number of each row marked. */
export function CompareView() {
  const t = useTranslations("compare");
  const ids = comparedIds(useSearchParams());
  const cards = useQueries({ queries: ids.map((id) => cardDetails(id)) });
  const advice = useQueries({ queries: ids.map((id) => cardAdvice(id)) });
  const prices = useQueries({ queries: ids.map((id) => cardPrice(id)) });
  const error = [...cards, ...advice, ...prices].find((query) => query.error)?.error;
  const columns = ids.flatMap((_, index) => {
    const [owned, result, price] = [cards[index]?.data, advice[index]?.data, prices[index]?.data];
    return owned && result && price ? [{ owned, result, price }] : [];
  });
  return (
    <>
      <PageHeader
        title={t("title")}
        intro={t("intro")}
        crumbs={[{ href: "/opportunities", label: t("back") }]}
      />
      {ids.length < 2 && <Empty icon={Columns3} title={t("tooFew")} />}
      {ids.length >= 2 && error && <ErrorNotice error={error} />}
      {ids.length >= 2 && !error && columns.length < ids.length && <Skeleton className="h-96" />}
      {ids.length >= 2 && columns.length === ids.length && <Comparison columns={columns} />}
    </>
  );
}

function Comparison({ columns }: { columns: Column[] }) {
  const t = useTranslations("compare");
  const figures = useFigures();
  return (
    // The table scrolls inside its frame, and by keyboard too.
    <div className="overflow-x-auto panel" tabIndex={0} role="region" aria-label={t("title")}>
      <table className="w-full text-sm">
        <thead>
          <tr className="align-bottom">
            <td className="sticky start-0 bg-surface p-3" />
            {columns.map(({ owned }) => (
              <th
                key={owned.id}
                scope="col"
                className="min-w-31 px-3 pt-3 pb-3 text-start font-normal"
              >
                <span className="mb-2 block w-20">
                  <CardPicture item={owned} size="tile" />
                </span>
                <Link
                  href={`/cards/${owned.id}`}
                  className="font-medium hover:text-action hover:underline"
                >
                  <bdi>{owned.card.name}</bdi>
                </Link>
                <span className="block text-xs text-muted">
                  <bdi>
                    {[owned.card.number, setLabel(owned.card), printing(owned.card)]
                      .filter(Boolean)
                      .join(" · ")}
                  </bdi>
                </span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {figures.map((figure) => (
            <Row key={figure.label} figure={figure} columns={columns} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Row({ figure, columns }: { figure: Figure; columns: Column[] }) {
  const t = useTranslations("compare");
  const isSameCurrency = new Set(columns.map(({ result }) => result.currency)).size === 1;
  const winners = best(
    columns.map((column) => {
      const value = figure.value?.(column);
      // Amounts in different currencies cannot be compared.
      return value === null || value === undefined || !isSameCurrency ? null : Number(value);
    }),
    !figure.isLowerBetter,
  );
  return (
    <tr className="border-t border-line align-top">
      <th
        scope="row"
        className="sticky start-0 w-44 min-w-24 bg-surface px-3 py-2 text-start font-normal text-muted"
      >
        {figure.label}
      </th>
      {columns.map((column, index) => (
        <td
          key={column.owned.id}
          className={winners.has(index) ? "px-3 py-2 font-semibold" : "px-3 py-2"}
        >
          {figure.show(column) ?? <span className="text-muted">{t("unknown")}</span>}
          {winners.has(index) && (
            <Check size={16} className="ms-1 inline text-good" role="img" aria-label={t("best")} />
          )}
        </td>
      ))}
    </tr>
  );
}

function FirstReason({ advice, currency }: CardAdvice) {
  return useReasons(currency)(advice)[0];
}

function Signed({ amount, currency }: { amount: string; currency: string }) {
  return <bdi>{useSignedMoney(currency)(amount)}</bdi>;
}

function useFigures(): Figure[] {
  const t = useTranslations();
  const format = useFormatter();
  const money = useMoney();
  const percent = (fraction: string | null | undefined, isSigned = false) =>
    fraction === null || fraction === undefined ? null : (
      <bdi>
        {format.number(Number(fraction), {
          style: "percent",
          maximumFractionDigits: 1,
          signDisplay: isSigned ? "exceptZero" : "auto",
        })}
      </bdi>
    );
  const amount = (value: string | null | undefined, { result }: Column) =>
    value ? <bdi>{money(value, result.currency)}</bdi> : null;
  const signed = (value: string | null | undefined, { result }: Column) =>
    value ? <Signed amount={value} currency={result.currency} /> : null;
  const lastQuarter = ({ price }: Column) =>
    price.changes.find(({ days }) => days === 90)?.fraction;
  return [
    {
      label: t("advice.category"),
      show: (column) => (
        <>
          <Verdict category={column.result.advice.category} />
          <span className="mt-1 block text-xs font-normal text-muted">
            <FirstReason {...column.result} />
          </span>
        </>
      ),
    },
    {
      label: t("compare.score"),
      value: ({ result }) => result.advice.score,
      show: ({ result }) => result.advice.score,
    },
    {
      label: t("compare.rawValue"),
      show: (column) => amount(column.result.raw_value, column),
    },
    {
      label: t("advice.gain"),
      value: ({ result }) => result.advice.expectation?.versus_raw,
      show: (column) => signed(column.result.advice.expectation?.versus_raw, column),
    },
    {
      label: t("compare.returnOnGrading"),
      value: ({ result }) => result.advice.expectation?.return_on_grading,
      show: ({ result }) => percent(result.advice.expectation?.return_on_grading, true),
    },
    {
      label: t("compare.chanceOfLoss"),
      value: ({ result }) => result.advice.expectation?.chance_of_loss,
      isLowerBetter: true,
      show: ({ result }) => percent(result.advice.expectation?.chance_of_loss),
    },
    {
      label: t("advice.downside"),
      value: ({ result }) => result.advice.downside,
      show: (column) => signed(column.result.advice.downside, column),
    },
    {
      label: t("advice.upside"),
      value: ({ result }) => result.advice.upside,
      show: (column) => signed(column.result.advice.upside, column),
    },
    {
      label: t("compare.topValue"),
      show: (column) => amount(column.result.advice.top_value, column),
    },
    {
      label: t("advice.needed"),
      show: (column) => amount(column.result.advice.needed_top_value, column),
    },
    {
      label: t("advice.gradingCost"),
      value: ({ result }) => result.advice.grading_cost,
      isLowerBetter: true,
      show: (column) => amount(column.result.advice.grading_cost, column),
    },
    {
      label: t("compare.lastQuarter"),
      value: lastQuarter,
      show: (column) => percent(lastQuarter(column), true),
    },
    {
      label: t("compare.weekly"),
      value: ({ price }) => price.analysis?.volatility?.weekly,
      isLowerBetter: true,
      show: ({ price }) => percent(price.analysis?.volatility?.weekly),
    },
    {
      label: t("compare.confidence"),
      show: ({ price }) =>
        price.analysis && <ConfidenceNote confidence={price.analysis.confidence} />,
    },
    {
      label: t("advice.score_data_quality"),
      value: ({ result }) => result.advice.scores.data_quality,
      show: ({ result }) => result.advice.scores.data_quality,
    },
  ];
}
