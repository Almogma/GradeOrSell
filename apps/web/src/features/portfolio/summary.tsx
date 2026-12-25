"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import type { ReactNode } from "react";
import { useMoney } from "@/features/cards/describe";
import { noFilters, toAddress } from "@/features/cards/filters";
import type { Portfolio } from "@/lib/api/client";

/** The value of everything, with what is missing from it next to it. */
export function PortfolioSummary({ portfolio }: { portfolio: Portfolio }) {
  const t = useTranslations("portfolio");
  const money = useMoney();
  const { source, copies, graded, priced, review, without_cost } = portfolio;
  const priceable = copies - graded;
  const total = (amounts: Portfolio["estimates"]) =>
    amounts.map(({ amount, currency }) => money(amount, currency)).join(" + ") || t("unknown");
  return (
    <dl className="mb-8 grid gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-3">
      {source && (
        <Figure
          name={t("estimate")}
          value={total(portfolio.estimates)}
          note={t("estimateNote", { priced, total: priceable, source })}
        />
      )}
      <Figure
        name={t("invested")}
        value={total(portfolio.invested)}
        note={without_cost > 0 ? t("withoutCost", { count: without_cost }) : undefined}
      />
      <Figure
        name={t("items")}
        value={t("number", { count: copies })}
        note={t("kinds", { raw: portfolio.raw, graded, sealed: portfolio.sealed })}
      >
        {review > 0 && (
          <Link
            href={toAddress({ ...noFilters, price: "review" })}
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
