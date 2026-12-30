"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { ExternalLink, Plus, Trash2 } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ConfidenceBadge } from "@/components/ui/confidence-badge";
import { cn } from "@/lib/cn";
import { Dialog } from "@/components/ui/dialog";
import { ErrorNotice, LoadError, Skeleton } from "@/components/ui/notice";
import { api, unwrap, type CardInfo, type Sales, type SaleSummary } from "@/lib/api/client";
import { CollectedPanel } from "@/features/graded-sales/collected-panel";
import { useMoney } from "./describe";
import { soldSearchUrl, type SoldGrade } from "./ebay";
import { cardSales } from "./queries";
import { SaleForm, useSalesRefresh, type SaleStart } from "./sale-form";
import { SaleChart } from "./sale-chart";
import { bucketKey } from "./sale-points";

type Bucket = Pick<SaleSummary, "grading_company" | "grade" | "condition">;

/** How many of the latest sales are in sight at once. */
const FEW = 8;

/** Completed sales of exactly this printing, recorded by the user or collected. */
export function SalesPanel({
  cardId,
  card,
  currency,
  hasMarket,
}: {
  cardId: string;
  card: CardInfo;
  currency: string;
  /** Whether the graded sales already have a chart above. */
  hasMarket: boolean;
}) {
  const isSealed = card.kind === "sealed";
  const t = useTranslations("sales");
  const sales = useQuery(cardSales(cardId));
  const name = useBucketName(isSealed);
  const [adding, setAdding] = useState<SaleStart | null>(null);
  return (
    <section aria-labelledby="sales-title" className="min-w-0 panel">
      <div className="flex min-h-12 flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-2">
        <div className="min-w-0">
          <h2 id="sales-title" className="text-lg font-semibold">
            {t("title")}
          </h2>
          <p className="text-xs text-muted">{t("intro")}</p>
        </div>
        <Button
          variant="secondary"
          onClick={() => setAdding({ currency, grade: null, marketplace: "", rows: 1 })}
        >
          <Plus size={15} aria-hidden="true" />
          {t("record")}
        </Button>
      </div>
      {sales.isPending && (
        <div className="px-4 pb-4">
          <Skeleton className="h-40" />
        </div>
      )}
      {sales.isError && <LoadError error={sales.error} />}
      {sales.data?.items.length === 0 && (
        <p className="border-t border-line px-4 py-6 text-center text-sm text-muted">
          {t("nothing")}
        </p>
      )}
      {sales.data && sales.data.items.length > 0 && (
        <>
          <Summaries sales={sales.data} isSealed={isSealed} />
          <div className="px-4 empty:hidden">
            <SaleChart sales={sales.data} name={name} withoutTopGrades={hasMarket && !isSealed} />
          </div>
          <SaleList cardId={cardId} sales={sales.data} isSealed={isSealed} />
        </>
      )}
      <div className="grid gap-3 border-t border-line px-4 py-3">
        <EbayLinks
          card={card}
          onOpen={(grade) =>
            // Three sales are the fewest that make a value. eBay.com sells in dollars.
            setAdding({ currency: "USD", grade, marketplace: "eBay", rows: 3 })
          }
        />
        {!isSealed && <CollectedPanel cardId={cardId} />}
      </div>
      <Dialog
        open={adding !== null}
        onOpenChange={(open) => !open && setAdding(null)}
        title={t("record")}
      >
        {adding && (
          <SaleForm cardId={cardId} card={card} start={adding} onDone={() => setAdding(null)} />
        )}
      </Dialog>
    </section>
  );
}

/** The names of the sources that sales are collected from. */
const providers: Record<string, string> = { assetra: "Assetra" };

const searches: { label: string; grade: SoldGrade }[] = [
  { label: "PSA 10", grade: { company: "PSA", grade: "10" } },
  { label: "PSA 9", grade: { company: "PSA", grade: "9" } },
  { label: "RAW", grade: null },
];

/** Opens the search in a new tab, and the form that waits for its results in this one. */
function EbayLinks({ card, onOpen }: { card: CardInfo; onOpen: (grade: SoldGrade) => void }) {
  const t = useTranslations("sales");
  const shown = card.kind === "sealed" ? [{ label: t("soldItems"), grade: null }] : searches;
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span className="text-muted">{t("onEbay")}</span>
      {shown.map(({ label, grade }) => (
        <a
          key={label}
          href={soldSearchUrl(card, grade)}
          target="_blank"
          rel="noreferrer"
          onClick={() => onOpen(grade)}
          className="inline-flex min-h-control items-center gap-1.5 rounded-md border border-control/70 px-3 font-medium transition-colors hover:border-control hover:bg-raised"
        >
          <bdi>{label}</bdi>
          <ExternalLink size={15} aria-hidden="true" />
        </a>
      ))}
    </div>
  );
}

function useBucketName(isSealed: boolean) {
  const t = useTranslations();
  return ({ grading_company, grade, condition }: Bucket) => {
    if (isSealed) return t("cards.sealedItem");
    if (grading_company) return `${grading_company} ${grade}`;
    return `RAW · ${condition ? t(`conditions.${condition}`) : ""}`;
  };
}

const head = "px-2 py-1.5 text-xs font-medium text-muted first:ps-4 last:pe-4";
const cell = "px-2 py-2 first:ps-4 last:pe-4";

/** What each grade sells for, by the middle of its recent sales. */
function Summaries({ sales, isSealed }: { sales: Sales; isSealed: boolean }) {
  const t = useTranslations("sales");
  const format = useFormatter();
  const money = useMoney();
  const name = useBucketName(isSealed);
  return (
    <table className="w-full border-t border-line text-sm">
      <caption className="sr-only">{t("byGrade")}</caption>
      <thead className="bg-raised/50">
        <tr>
          <th scope="col" className={cn(head, "text-start")}>
            {t("what")}
          </th>
          <th scope="col" className={cn(head, "text-end")}>
            {t("value")}
          </th>
          <th scope="col" className={cn(head, "text-end max-sm:hidden")}>
            {t("rangeAndNewest")}
          </th>
          <th scope="col" className={cn(head, "text-end")}>
            {t("trust")}
          </th>
        </tr>
      </thead>
      <tbody>
        {sales.summaries.map((item) => (
          <tr key={bucketKey(item)} className="border-t border-line align-top">
            <th scope="row" className={cn(cell, "text-start font-medium")}>
              <bdi>{name(item)}</bdi>
            </th>
            <td className={cn(cell, "text-end")}>
              {item.value ? (
                <>
                  <bdi className="text-base font-semibold">{money(item.value, item.currency)}</bdi>
                  <span className="block text-xs text-muted">
                    {t("medianOf", { count: item.recent, days: item.days })}
                  </span>
                  {item.average && (
                    <span className="block text-xs text-muted">
                      {t.rich("average", {
                        amount: () => <bdi>{money(item.average, item.currency)}</bdi>,
                      })}
                    </span>
                  )}
                </>
              ) : (
                <span className="text-muted">{t("tooFew", { count: item.recent })}</span>
              )}
            </td>
            <td className={cn(cell, "text-end max-sm:hidden")}>
              <bdi>{money(item.low, item.currency)}</bdi>
              {item.low !== item.high && (
                <>
                  {" – "}
                  <bdi>{money(item.high, item.currency)}</bdi>
                </>
              )}
              <span className="block text-xs text-muted">
                {format.dateTime(new Date(item.newest), { dateStyle: "medium", timeZone: "UTC" })}
                {" · "}
                {t("lastQuarter", { count: item.last_quarter })}
              </span>
            </td>
            <td className={cn(cell, "text-end")}>
              {item.confidence ? <ConfidenceBadge confidence={item.confidence} /> : "–"}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Every known sale, the newest first. */
function SaleList({
  cardId,
  sales,
  isSealed,
}: {
  cardId: string;
  sales: Sales;
  isSealed: boolean;
}) {
  const t = useTranslations("sales");
  const format = useFormatter();
  const money = useMoney();
  const name = useBucketName(isSealed);
  const refresh = useSalesRefresh(cardId);
  const [isOpen, setOpen] = useState(false);
  const remove = useMutation({
    mutationFn: (sale_id: string) =>
      unwrap(
        api.DELETE("/api/v1/cards/{card_id}/sales/{sale_id}", {
          params: { path: { card_id: cardId, sale_id } },
        }),
      ),
    onSuccess: refresh,
  });
  const newest = sales.items.toSorted((one, other) => other.sold_on.localeCompare(one.sold_on));
  return (
    <div className="border-t border-line">
      <h3 className="px-4 pt-3 pb-1.5 text-sm font-medium">{t("recent")}</h3>
      <ErrorNotice error={remove.error} />
      <table className="w-full text-sm max-[22rem]:text-xs">
        <thead className="bg-raised/50">
          <tr>
            <th scope="col" className={cn(head, "text-start")}>
              {t("soldOn")}
            </th>
            <th scope="col" className={cn(head, "text-start")}>
              {t("what")}
            </th>
            <th scope="col" className={cn(head, "text-start max-sm:hidden")}>
              {t("kind")}
            </th>
            <th scope="col" className={cn(head, "text-start max-sm:hidden")}>
              {t("marketplace")}
            </th>
            <th scope="col" className={cn(head, "text-end")}>
              {t("amount")}
            </th>
            <th scope="col" className={cn(head, "w-12")}>
              <span className="sr-only">{t("actions")}</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {(isOpen ? newest : newest.slice(0, FEW)).map((sale) => {
            const amount = money(sale.amount, sale.currency) ?? "";
            const date = format.dateTime(new Date(sale.sold_on), {
              dateStyle: "medium",
              timeZone: "UTC",
            });
            const place = sale.marketplace || (sale.url && new URL(sale.url).hostname);
            return (
              <tr key={sale.id} className="border-t border-line">
                <td className={cn(cell, "py-1 whitespace-nowrap text-muted")}>{date}</td>
                <td className={cn(cell, "py-1")}>
                  <bdi className="whitespace-normal">{name(sale)}</bdi>
                  {sale.is_unusual && (
                    <span className="block text-xs text-warn">{t("unusual")}</span>
                  )}
                </td>
                <td className={cn(cell, "py-1 text-muted max-sm:hidden")}>{t(sale.kind)}</td>
                <td className={cn(cell, "py-1 wrap-anywhere max-sm:hidden")}>
                  {sale.url ? (
                    <a
                      href={sale.url}
                      target="_blank"
                      rel="noreferrer"
                      className="font-medium text-action hover:underline"
                    >
                      <bdi className="whitespace-normal">{place}</bdi>
                    </a>
                  ) : (
                    <bdi className="whitespace-normal">{place}</bdi>
                  )}
                  {sale.provider && (
                    <span className="text-xs text-muted">
                      {" "}
                      {t.rich("through", {
                        source: () => <bdi>{providers[sale.provider] ?? sale.provider}</bdi>,
                      })}
                    </span>
                  )}
                </td>
                <td className={cn(cell, "py-1 text-end font-semibold")}>
                  <bdi>{amount}</bdi>
                </td>
                <td className={cn(cell, "py-1 ps-0")}>
                  <Button
                    variant="quiet"
                    size="icon"
                    className="size-8 pointer-coarse:size-control"
                    aria-label={t("remove", { amount, date })}
                    busy={remove.isPending && remove.variables === sale.id}
                    onClick={() => remove.mutate(sale.id)}
                  >
                    <Trash2 size={15} aria-hidden="true" />
                  </Button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {newest.length > FEW && !isOpen && (
        <div className="border-t border-line px-2 py-1">
          <Button variant="quiet" onClick={() => setOpen(true)}>
            {t("all", { count: newest.length })}
          </Button>
        </div>
      )}
    </div>
  );
}
