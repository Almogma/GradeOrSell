"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";
import { ErrorNotice, LoadError, Skeleton } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { Stat } from "@/components/ui/stat";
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
  if (sold.isPending) return <Skeleton className="h-40" />;
  if (sold.isError) return <LoadError error={sold.error} />;
  const { price, fees, sold_on, sold_to, result } = sold.data;
  const figures = [
    [t("price"), money(price, sold.data.currency)],
    [t("fees"), money(fees, sold.data.currency)],
    [t("cost"), money(result.cost, currency)],
    [t("soldTo"), sold_to],
  ] as const;
  return (
    <Panel
      title={t("soldTitle", {
        date: format.dateTime(new Date(sold_on), { dateStyle: "medium", timeZone: "UTC" }),
      })}
      actions={
        <Button variant="secondary" busy={takeBack.isPending} onClick={() => takeBack.mutate()}>
          {t("takeBack")}
        </Button>
      }
    >
      <ErrorNotice error={takeBack.error} />
      <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-5">
        <Stat label={t("profit")} value={<SoldResult result={result} currency={currency} />} />
        {figures
          .filter(([, value]) => Boolean(value))
          .map(([name, value]) => (
            <Stat key={name} label={name} value={<bdi>{value}</bdi>} />
          ))}
      </dl>
    </Panel>
  );
}
