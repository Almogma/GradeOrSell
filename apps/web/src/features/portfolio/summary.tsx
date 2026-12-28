"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import type { ReactNode } from "react";
import { ConvertedNote } from "@/components/converted-note";
import { useMoney } from "@/features/cards/describe";
import { noFilters, toAddress } from "@/features/cards/filters";
import { useSignedMoney } from "@/features/grading/result";
import type { Portfolio } from "@/lib/api/client";
import { cn } from "@/lib/cn";

/** The value of everything, with what is missing from it next to it. */
export function PortfolioSummary({
  portfolio,
  game = "",
}: {
  portfolio: Portfolio;
  /** Set when the figures are only of this game. */
  game?: string;
}) {
  const t = useTranslations("portfolio");
  const money = useMoney();
  const signed = useSignedMoney(portfolio.currency);
  const { source, copies, graded, priced, review, without_cost } = portfolio;
  const priceable = copies - graded;
  // Without a rate for every part, the amounts stay in their own currencies.
  const total = (amounts: Portfolio["estimates"], converted: string | null) =>
    (amounts.length > 0 && money(converted, portfolio.currency)) ||
    amounts.map(({ amount, currency }) => money(amount, currency)).join(" + ") ||
    t("unknown");
  return (
    <dl
      className={cn(
        "mb-8 grid gap-px overflow-hidden rounded-xl border border-line bg-line",
        source ? "sm:grid-cols-3" : "sm:grid-cols-2",
      )}
    >
      {source && (
        <Figure
          name={t("estimate")}
          value={total(portfolio.estimates, portfolio.estimate_total)}
          note={t("estimateNote", { priced, total: priceable, source })}
        >
          {portfolio.rate_day && <ConvertedNote day={portfolio.rate_day} />}
        </Figure>
      )}
      <Figure name={t("invested")} value={total(portfolio.invested, portfolio.invested_total)}>
        {without_cost > 0 && (
          <Link
            href={toAddress({ ...noFilters, game, cost: "missing" })}
            className="block font-semibold text-action hover:underline"
          >
            {t("withoutCost", { count: without_cost })}
          </Link>
        )}
        {portfolio.gain && (
          <span className="block">
            {t.rich("gain", {
              amount: () => <bdi>{signed(portfolio.gain?.amount ?? null)}</bdi>,
              count: portfolio.gain.copies,
            })}
          </span>
        )}
      </Figure>
      <Figure
        name={t("items")}
        value={t("number", { count: copies })}
        note={t("kinds", { raw: portfolio.raw, graded, sealed: portfolio.sealed })}
      >
        {review > 0 && (
          <Link
            href={toAddress({ ...noFilters, game, price: "review" })}
            className="block font-semibold text-action hover:underline"
          >
            {t("review", { count: review })}
          </Link>
        )}
      </Figure>
    </dl>
  );
}

function Figure({
  name,
  value,
  note,
  children,
}: {
  name: string;
  value: string;
  note?: string;
  children?: ReactNode;
}) {
  return (
    <div className="bg-surface px-5 py-4">
      <dt className="text-sm text-muted">{name}</dt>
      <dd className="mt-1 text-2xl font-semibold break-words">
        <bdi>{value}</bdi>
      </dd>
      <dd className="mt-1 text-sm text-muted">
        {note} {children}
      </dd>
    </div>
  );
}
