"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { ConvertedNote } from "@/components/converted-note";
import { Delta } from "@/components/ui/delta";
import { Hint } from "@/components/ui/hint";
import { Stat, StatStrip } from "@/components/ui/stat";
import { useMoney } from "@/features/cards/describe";
import { noFilters, toAddress } from "@/features/cards/filters";
import type { Part } from "@/features/cards/queries";
import { soldPage } from "@/features/selling/queries";
import type { Portfolio } from "@/lib/api/client";
import { cn } from "@/lib/cn";

const link = "font-medium text-action hover:underline";

/** The value of everything, or of a part, with what is missing from each number under it. */
export function PortfolioSummary({
  portfolio,
  part = {},
  className,
}: {
  portfolio: Portfolio;
  part?: Part;
  className?: string;
}) {
  const t = useTranslations("portfolio");
  const format = useFormatter();
  const money = useMoney();
  const sold = useQuery(soldPage(1));
  const {
    source,
    copies,
    raw,
    graded,
    sealed,
    priced,
    without_cost,
    gain,
    currency,
    graded_holdings,
  } = portfolio;
  const priceable = copies - graded;
  const list = { ...noFilters, game: part.game ?? "", collection: part.collection ?? "" };
  // Without a rate for every part, the amounts stay in their own currencies.
  const total = (amounts: Portfolio["estimates"], converted: string | null) =>
    (amounts.length > 0 && money(converted, currency)) ||
    amounts.map((one) => money(one.amount, one.currency)).join(" + ") ||
    t("unknown");
  const kinds = [
    { name: t("rawCount", { count: raw }), count: raw, color: "bg-grade-raw" },
    { name: t("gradedCount", { count: graded }), count: graded, color: "bg-grade-ten" },
    { name: t("sealedCount", { count: sealed }), count: sealed, color: "bg-grade-nine" },
  ].filter(({ count }) => count > 0);
  // Sales are of the whole collection, so they are not beside the numbers of a part.
  const isPart = Object.values(part).some(Boolean);
  const hasSold = !isPart && (sold.data?.copies ?? 0) > 0;
  return (
    <StatStrip
      className={cn(
        "grid-cols-2",
        hasSold ? "lg:grid-cols-5" : source ? "lg:grid-cols-4" : "lg:grid-cols-2",
        className,
      )}
    >
      {source && (
        <Stat
          className={hasSold ? "max-lg:col-span-2" : undefined}
          label={
            <>
              {t("estimate")}{" "}
              <Hint label={t("aboutEstimate")}>
                {t("estimateNote", { source })}{" "}
                {portfolio.rate_day && <ConvertedNote day={portfolio.rate_day} />}
              </Hint>
            </>
          }
          value={<bdi>{total(portfolio.estimates, portfolio.estimate_total)}</bdi>}
          note={
            <>
              {t("pricedOf", { priced, total: priceable })}
              {graded > 0 && (
                <span className="block">
                  {t.rich("gradedValue", {
                    valued: graded_holdings.valued,
                    graded,
                    amount: () => <bdi>{money(graded_holdings.amount, currency)}</bdi>,
                  })}
                </span>
              )}
            </>
          }
        />
      )}
      <Stat
        label={t("invested")}
        value={<bdi>{total(portfolio.invested, portfolio.invested_total)}</bdi>}
        note={
          without_cost > 0 && (
            <Link href={toAddress({ ...list, cost: "missing" })} className={link}>
              {t("withoutCost", { count: without_cost })}
            </Link>
          )
        }
      />
      {source && (
        <Stat
          label={t("unrealized")}
          value={gain ? <Delta amount={Number(gain.amount)} currency={currency} /> : t("unknown")}
          note={
            gain && (
              <>
                {Number(gain.cost) > 0 && (
                  <bdi>
                    {format.number(Number(gain.amount) / Number(gain.cost), {
                      style: "percent",
                      maximumFractionDigits: 1,
                      signDisplay: "exceptZero",
                    })}
                  </bdi>
                )}{" "}
                {t("gainOf", { count: gain.copies })}
              </>
            )
          }
        />
      )}
      {hasSold && sold.data && (
        <Stat
          label={t("realized")}
          value={
            sold.data.profit === null ? (
              t("unknown")
            ) : (
              <Delta amount={Number(sold.data.profit)} currency={sold.data.currency} />
            )
          }
          note={
            <Link href="/sold" className={link}>
              {t("soldCount", { count: sold.data.copies })}
            </Link>
          }
        />
      )}
      <Stat
        label={t("items")}
        value={format.number(copies)}
        note={
          <>
            <span aria-hidden="true" className="my-1 flex h-1.5 gap-0.5" dir="ltr">
              {kinds.map(({ name, count, color }) => (
                <span
                  key={name}
                  className={cn("min-w-1 rounded-xs", color)}
                  style={{ flexGrow: count }}
                />
              ))}
            </span>
            {kinds.map(({ name, color }) => (
              <span key={name} className="me-2.5 inline-flex items-center gap-1">
                <span aria-hidden="true" className={cn("size-1.5 rounded-xs", color)} />
                {name}
              </span>
            ))}
          </>
        }
      />
    </StatStrip>
  );
}
