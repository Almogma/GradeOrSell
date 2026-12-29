"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { ConvertedNote } from "@/components/converted-note";
import { Button } from "@/components/ui/button";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PriceTarget } from "@/features/alerts/price-target";
import { api, unwrap, type CardPrice, type PriceProduct } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { ConfidenceNote } from "./confidence";
import { useMoney } from "./describe";
import { Picture } from "./picture";
import { PriceChart } from "./price-chart";
import { cardPrice, cardsKey } from "./queries";

/** What a source thinks this printing is worth, and which of its products that is. */
export function PricePanel({ cardId, isGraded }: { cardId: string; isGraded: boolean }) {
  const t = useTranslations("prices");
  const price = useQuery(cardPrice(cardId));
  if (price.isPending) return <Skeleton className="h-32" />;
  if (price.isError) return <ErrorNotice error={price.error} />;
  if (!price.data.source) return null;
  const { product, converted } = price.data;
  const amount = converted?.amount ?? product?.amount;
  const currency = converted?.currency ?? product?.currency;
  return (
    <section aria-labelledby="price-title" className="panel p-5 sm:p-6">
      <h2 id="price-title" className="font-semibold">
        {t("title")}
      </h2>
      <CurrentPrice price={price.data} />
      {isGraded && <p className="mt-2 text-sm font-semibold">{t("notForGraded")}</p>}
      <History price={price.data} />
      {!isGraded && amount && currency && (
        <PriceTarget cardId={cardId} today={{ amount, currency }} />
      )}
      <Chooser cardId={cardId} price={price.data} />
    </section>
  );
}

function CurrentPrice({ price }: { price: CardPrice }) {
  const { product, converted, status, source, analysis } = price;
  const t = useTranslations("prices");
  const format = useFormatter();
  const money = useMoney();
  if (!product) {
    return <p className="mt-2 text-muted">{t(status === "review" ? "needsReview" : "noMatch")}</p>;
  }
  return (
    <>
      <p className="label-type mt-1 text-4xl">
        <bdi>
          {money(converted?.amount, converted?.currency) ??
            money(product.amount, product.currency) ??
            t("noPrice")}
        </bdi>
      </p>
      {converted && (
        <p className="mt-1 text-sm">
          <bdi>{money(product.amount, product.currency)}</bdi>.{" "}
          <ConvertedNote day={converted.rate_day} />
        </p>
      )}
      <p className="mt-1 text-sm text-muted">
        {t(price.is_near_mint ? "explanation" : "explanationAnyCondition", {
          source: source ?? "",
          date: format.dateTime(new Date(product.seen_at), { dateStyle: "medium" }),
        })}
      </p>
      {analysis && (
        <p className="mt-1 text-sm text-muted">
          <ConfidenceNote confidence={analysis.confidence} />
        </p>
      )}
      <p className="mt-3 text-sm">
        <a
          href={product.url}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1.5 font-semibold text-action hover:underline"
        >
          <bdi>{describe(product)}</bdi>
          <ExternalLink size={15} aria-label={t("opensSource")} />
        </a>
      </p>
    </>
  );
}

function describe(product: PriceProduct): string {
  return [product.name, product.number, product.set_name, product.finish]
    .filter(Boolean)
    .join(" · ");
}

function History({ price: { history, changes, product, analysis } }: { price: CardPrice }) {
  const t = useTranslations("prices");
  const format = useFormatter();
  const [days, setDays] = useState<number>();
  // One entry is only today's price again.
  if (!product || history.length < 2) return null;
  return (
    <>
      <PriceChart history={history} currency={product.currency} days={days} />
      {changes.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label={t("period")}>
          {changes.map((change) => (
            <Period
              key={change.days}
              isShown={days === change.days}
              onShow={() => setDays(change.days)}
              name={t("lastDays", { days: change.days })}
            >
              <bdi className={Number(change.fraction) < 0 ? "text-danger" : "text-good"}>
                {format.number(Number(change.fraction), {
                  style: "percent",
                  maximumFractionDigits: 1,
                  signDisplay: "exceptZero",
                })}
              </bdi>
            </Period>
          ))}
          <Period
            isShown={days === undefined}
            onShow={() => setDays(undefined)}
            name={t("allTime")}
          />
        </div>
      )}
      <details className="mt-3 text-sm">
        <summary className="min-h-11 cursor-pointer content-center font-semibold">
          {t("history")}
        </summary>
        {analysis && <Movement analysis={analysis} currency={product.currency} />}
        <PastPrices history={history} currency={product.currency} />
      </details>
    </>
  );
}

/** How the price changed over some days. Pressing it shows the same days in the chart. */
function Period({
  isShown,
  onShow,
  name,
  children,
}: {
  isShown: boolean;
  onShow: () => void;
  name: string;
  children?: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={isShown}
      onClick={onShow}
      className={cn(
        "grid min-h-11 flex-1 place-content-center justify-items-center rounded-lg border px-3 py-1.5 text-sm whitespace-nowrap transition-colors",
        isShown ? "border-ink bg-raised" : "border-line hover:bg-raised",
      )}
    >
      <span className={isShown ? "text-ink" : "text-muted"}>{name}</span>{" "}
      <span className="font-semibold">{children}</span>
    </button>
  );
}

function PastPrices({
  history,
  currency,
}: Pick<CardPrice, "history"> & { currency: string | null }) {
  const t = useTranslations("prices");
  const format = useFormatter();
  const money = useMoney();
  return (
    <ul className="mt-4 max-h-64 max-w-sm divide-y divide-line overflow-y-auto">
      {history.toReversed().map(({ observed_at, amount }) => (
        <li key={observed_at} className="flex justify-between gap-4 py-2">
          <time dateTime={observed_at}>
            {format.dateTime(new Date(observed_at), { dateStyle: "medium" })}
          </time>
          <bdi>{money(amount, currency) ?? t("noPrice")}</bdi>
        </li>
      ))}
    </ul>
  );
}

/** The lowest and highest prices, and how much the price moves in a usual week. */
function Movement({
  analysis: { volatility, ranges, confidence },
  currency,
}: {
  analysis: NonNullable<CardPrice["analysis"]>;
  currency: string | null;
}) {
  const t = useTranslations("prices");
  const format = useFormatter();
  const money = useMoney();
  const price = (amount: string, at: string) => (
    <>
      <bdi className="font-semibold">{money(amount, currency)}</bdi>{" "}
      <span className="block text-muted">
        {format.dateTime(new Date(at), { dateStyle: "medium" })}
      </span>
    </>
  );
  return (
    <>
      {ranges.length > 0 && (
        <table className="mt-4 w-full max-w-lg text-sm">
          <thead className="text-muted">
            <tr>
              {(["period", "lowest", "highest"] as const).map((column) => (
                <th key={column} scope="col" className="pb-1 text-start font-semibold">
                  {t(column)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ranges.map((range) => (
              <tr key={range.days} className="border-t border-line align-top">
                <th scope="row" className="py-2 pe-3 text-start font-semibold">
                  {t("lastDays", { days: range.days })}
                </th>
                <td className="py-2 pe-3">{price(range.low, range.low_at)}</td>
                <td className="py-2">{price(range.high, range.high_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {/* A price without sales looks steady, and is not. */}
      {!confidence.doubts.includes("frozen") && (
        <p className="mt-3 text-sm">
          {volatility
            ? t(volatility.stability, {
                weekly: format.number(Number(volatility.weekly), {
                  style: "percent",
                  maximumFractionDigits: 1,
                }),
              })
            : t("volatilityUnknown")}
        </p>
      )}
    </>
  );
}

const NONE = "none";

function Chooser({ cardId, price }: { cardId: string; price: CardPrice }) {
  const t = useTranslations("prices");
  const money = useMoney();
  const client = useQueryClient();
  const [choice, setChoice] = useState<string>();
  const choose = useMutation({
    mutationFn: (product_id: string | null) =>
      unwrap(
        api.PUT("/api/v1/cards/{card_id}/price", {
          params: { path: { card_id: cardId } },
          body: { product_id },
        }),
      ),
    onSuccess: async () => {
      setChoice(undefined);
      // All copies of this printing change, and so do the totals.
      await client.invalidateQueries({ queryKey: cardsKey });
    },
  });
  if (price.candidates.length === 0) return null;
  const current = price.product?.id ?? (price.status === "none" ? NONE : undefined);
  const selected = choice ?? current;
  return (
    <details className="mt-3 text-sm" open={price.status === "review" || undefined}>
      <summary className="min-h-11 cursor-pointer content-center font-semibold">
        {t(price.status === "review" ? "choose" : "change")}
      </summary>
      <fieldset>
        <legend className="sr-only">{t("choose")}</legend>
        <div className="max-h-96 overflow-y-auto">
          {price.candidates.map((product) => (
            <label
              key={product.id}
              className="flex min-h-11 items-center gap-3 border-t border-line py-2"
            >
              <input
                type="radio"
                name="product"
                className="size-5 shrink-0 accent-action"
                checked={selected === product.id}
                onChange={() => setChoice(product.id)}
              />
              <span className="aspect-[63/88] w-14 shrink-0 overflow-hidden rounded bg-raised">
                <Picture addresses={[product.picture_url].filter(Boolean)} />
              </span>
              <bdi className="min-w-0 flex-1 break-words">{describe(product)}</bdi>
              <bdi className="shrink-0 font-semibold">
                {money(product.amount, product.currency) ?? t("noPrice")}
              </bdi>
            </label>
          ))}
        </div>
        <label className="flex min-h-11 items-center gap-3 border-t border-line py-2">
          <input
            type="radio"
            name="product"
            className="size-5 shrink-0 accent-action"
            checked={selected === NONE}
            onChange={() => setChoice(NONE)}
          />
          {t("noneOfThese")}
        </label>
      </fieldset>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Button
          variant="secondary"
          disabled={choice === undefined || choice === current}
          busy={choose.isPending}
          onClick={() => choose.mutate(choice === NONE ? null : (choice ?? null))}
        >
          {t("confirm")}
        </Button>
        <ErrorNotice error={choose.error} />
      </div>
    </details>
  );
}
