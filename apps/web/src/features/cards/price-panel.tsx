"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { ConvertedNote } from "@/components/converted-note";
import { Button } from "@/components/ui/button";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { api, unwrap, type CardPrice, type PriceProduct } from "@/lib/api/client";
import { useMoney } from "./describe";
import { PriceChart } from "./price-chart";
import { cardPrice, cardsKey } from "./queries";

/** What a source thinks this printing is worth, and which of its products that is. */
export function PricePanel({ cardId, isGraded }: { cardId: string; isGraded: boolean }) {
  const t = useTranslations("prices");
  const price = useQuery(cardPrice(cardId));
  if (price.isPending) return <Skeleton className="mb-8 h-32 max-w-3xl" />;
  if (price.isError) return <ErrorNotice error={price.error} />;
  if (!price.data.source) return null;
  return (
    <section
      aria-labelledby="price-title"
      className="mb-8 max-w-3xl rounded-xl border border-line bg-surface p-5"
    >
      <h2 id="price-title" className="font-semibold">
        {t("title")}
      </h2>
      <CurrentPrice price={price.data} />
      {isGraded && <p className="mt-2 text-sm font-semibold">{t("notForGraded")}</p>}
      <History price={price.data} />
      <Chooser cardId={cardId} price={price.data} />
    </section>
  );
}

function CurrentPrice({ price }: { price: CardPrice }) {
  const { product, converted, status, source } = price;
  const t = useTranslations("prices");
  const format = useFormatter();
  const money = useMoney();
  if (!product) {
    return <p className="mt-2 text-muted">{t(status === "review" ? "needsReview" : "noMatch")}</p>;
  }
  return (
    <>
      <p className="mt-1 text-3xl font-semibold">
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

function History({ price: { history, changes, product } }: { price: CardPrice }) {
  const t = useTranslations("prices");
  const format = useFormatter();
  const money = useMoney();
  // One entry is only today's price again.
  if (!product || history.length < 2) return null;
  return (
    <>
      <PriceChart history={history} currency={product.currency} />
      {changes.length > 0 && (
        <dl className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-sm">
          {changes.map(({ days, before, fraction }) => (
            <div key={days} title={money(before, product.currency)}>
              <dt className="text-muted">{t("lastDays", { days })}</dt>
              <dd className="font-semibold">
                <bdi>
                  {format.number(Number(fraction), {
                    style: "percent",
                    maximumFractionDigits: 1,
                    signDisplay: "exceptZero",
                  })}
                </bdi>
              </dd>
            </div>
          ))}
        </dl>
      )}
      <details className="mt-3 text-sm">
        <summary className="min-h-11 cursor-pointer content-center font-semibold">
          {t("history")}
        </summary>
        <ul className="max-h-64 max-w-sm divide-y divide-line overflow-y-auto">
          {history.toReversed().map(({ observed_at, amount }) => (
            <li key={observed_at} className="flex justify-between gap-4 py-2">
              <time dateTime={observed_at}>
                {format.dateTime(new Date(observed_at), { dateStyle: "medium" })}
              </time>
              <bdi>{money(amount, product.currency) ?? t("noPrice")}</bdi>
            </li>
          ))}
        </ul>
      </details>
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
