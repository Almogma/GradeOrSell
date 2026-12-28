"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useMoney } from "@/features/cards/describe";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";
import { soldCard } from "./queries";
import { SoldResult } from "./result";

/** On the page of a copy that was sold: for how much, and what that earned. */
export function SoldPanel({ cardId, currency }: { cardId: string; currency: string }) {
  const t = useTranslations("selling");
  const format = useFormatter();
  const money = useMoney();
  const client = useQueryClient();
  const sold = useQuery(soldCard(cardId));
  const takeBack = useMutation({
    mutationFn: () =>
      unwrap(api.DELETE("/api/v1/sold/{card_id}", { params: { path: { card_id: cardId } } })),
    onSuccess: async () => {
      client.removeQueries({ queryKey: soldCard(cardId).queryKey });
      await client.invalidateQueries({ queryKey: cardsKey });
    },
  });
  if (sold.isPending) return <Skeleton className="mb-8 h-40 max-w-3xl" />;
  if (sold.isError) return <ErrorNotice error={sold.error} />;
  const { price, fees, sold_on, sold_to, result } = sold.data;
  const figures = [
    [t("price"), money(price, sold.data.currency)],
    [t("fees"), money(fees, sold.data.currency)],
    [t("cost"), money(result.cost, currency)],
    [t("soldTo"), sold_to],
  ] as const;
  return (
    <section
      aria-labelledby="sold-title"
      className="mb-8 max-w-3xl rounded-xl border border-line bg-surface p-5"
    >
      <h2 id="sold-title" className="label-type text-lg">
        {t("soldTitle", {
          date: format.dateTime(new Date(sold_on), { dateStyle: "medium", timeZone: "UTC" }),
        })}
      </h2>
      <p className="mt-3 text-sm text-muted">{t("profit")}</p>
      <p className="text-2xl">
        <SoldResult result={result} currency={currency} />
      </p>
      <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4">
        {figures
          .filter(([, value]) => Boolean(value))
          .map(([name, value]) => (
            <div key={name} className="min-w-0">
              <dt className="text-sm text-muted">{name}</dt>
              <dd className="font-semibold break-words">
                <bdi>{value}</bdi>
              </dd>
            </div>
          ))}
      </dl>
      <div className="mt-5">
        <Button variant="secondary" busy={takeBack.isPending} onClick={() => takeBack.mutate()}>
          {t("takeBack")}
        </Button>
        <ErrorNotice error={takeBack.error} />
      </div>
    </section>
  );
}
