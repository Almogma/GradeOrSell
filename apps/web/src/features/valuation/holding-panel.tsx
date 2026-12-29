"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { ConfidenceBadge } from "@/components/ui/confidence-badge";
import { Delta } from "@/components/ui/delta";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useMoney } from "@/features/cards/describe";
import { cardPrice, cardSales } from "@/features/cards/queries";
import type { Card } from "@/lib/api/client";
import { cn } from "@/lib/cn";

/**
 * What a graded card or a sealed product is worth beside what it cost. There is nothing to
 * decide about grading, so there is no advice.
 */
export function HoldingPanel({ item, className }: { item: Card; className?: string }) {
  const t = useTranslations("valuation");
  const money = useMoney();
  const { copy_info: copy, card } = item;
  const price = useQuery(cardPrice(item.id));
  const sales = useQuery(cardSales(item.id));
  const error = price.error ?? sales.error;
  if (error) return <ErrorNotice error={error} />;
  if (!price.data || !sales.data) return <Skeleton className={cn("h-48", className)} />;

  // For a graded copy only sales of its own grade count. The estimate is of a raw card.
  const own = sales.data.summaries.find(
    (one) => one.grading_company === copy.grading_company && one.grade === copy.grade && one.value,
  );
  const { product, converted, analysis } = price.data;
  const found =
    card.kind === "sealed"
      ? {
          amount: converted?.amount ?? product?.amount,
          currency: converted?.currency ?? product?.currency,
          confidence: analysis?.confidence,
        }
      : { amount: own?.value, currency: own?.currency, confidence: own?.confidence };
  const paid = copy.price && Number(copy.price) + Number(copy.expenses ?? 0);
  const change =
    paid && found.amount && found.currency === copy.currency
      ? Number(found.amount) - paid
      : undefined;
  return (
    <section aria-labelledby="holding-title" className={cn("min-w-0 panel p-4", className)}>
      <h2 id="holding-title" className="caption">
        {t("holding")}
      </h2>
      <p className="mt-1 text-4xl font-semibold tracking-tight">
        {found.amount ? (
          <bdi>{money(found.amount, found.currency)}</bdi>
        ) : (
          <span className="text-xl font-medium text-muted">{t("missing")}</span>
        )}
      </p>
      <p className="mt-1 text-sm text-muted">
        {card.kind === "sealed"
          ? t("holdingSealed")
          : own
            ? t("holdingSales", {
                count: own.recent,
                grade: `${copy.grading_company} ${copy.grade}`,
              })
            : t("holdingNone", {
                grade: [copy.grading_company, copy.grade ?? copy.grade_label]
                  .filter(Boolean)
                  .join(" "),
              })}
      </p>
      <dl className="mt-3 grid gap-2 border-t border-line pt-3 text-sm">
        <div className="flex justify-between gap-4">
          <dt className="text-muted">{t("cost")}</dt>
          <dd className="font-medium">
            {paid ? <bdi>{money(String(paid), copy.currency)}</bdi> : t("unknown")}
          </dd>
        </div>
        {change !== undefined && paid && copy.currency && (
          <div className="flex justify-between gap-4">
            <dt className="text-muted">{t("unrealized")}</dt>
            <dd>
              <Delta amount={change} fraction={change / paid} currency={copy.currency} />
            </dd>
          </div>
        )}
        {found.confidence && (
          <div className="flex justify-between gap-4">
            <dt className="text-muted">{t("confidence")}</dt>
            <dd>
              <ConfidenceBadge confidence={found.confidence} />
            </dd>
          </div>
        )}
      </dl>
    </section>
  );
}
