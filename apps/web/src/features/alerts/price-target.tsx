"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { useMoney } from "@/features/cards/describe";
import { cardPrice, cardTarget } from "@/features/cards/queries";
import { api, unwrap, type NewTarget } from "@/lib/api/client";

/** A price to wait for. Whether it has to rise or fall follows from the price of today. */
export function PriceTarget({ cardId }: { cardId: string }) {
  const price = useQuery(cardPrice(cardId));
  const { product, converted } = price.data ?? {};
  const amount = converted?.amount ?? product?.amount;
  const currency = converted?.currency ?? product?.currency;
  if (!amount || !currency) return null;
  return <Target cardId={cardId} today={{ amount, currency }} />;
}

function Target({
  cardId,
  today,
}: {
  cardId: string;
  today: { amount: string; currency: string };
}) {
  const t = useTranslations("target");
  const format = useFormatter();
  const money = useMoney();
  const client = useQueryClient();
  const params = { path: { card_id: cardId } };
  const target = useQuery(cardTarget(cardId));
  const onSuccess = () => client.invalidateQueries({ queryKey: cardTarget(cardId).queryKey });
  const save = useMutation({
    mutationFn: (body: NewTarget) =>
      unwrap(api.PUT("/api/v1/cards/{card_id}/target", { params, body })),
    onSuccess,
  });
  const remove = useMutation({
    mutationFn: () => unwrap(api.DELETE("/api/v1/cards/{card_id}/target", { params })),
    onSuccess,
  });
  if (target.isPending) return null;
  const { data } = target;
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const amount = String(new FormData(event.currentTarget).get("target"));
    save.mutate({ amount, direction: Number(amount) >= Number(today.amount) ? "above" : "below" });
  };
  return (
    <section aria-labelledby="target-title" className="panel p-4">
      <h2 id="target-title" className="text-lg font-semibold">
        {t("title")}
      </h2>
      <ErrorNotice error={target.error ?? save.error ?? remove.error} />
      <p role="status" className="mt-1 text-sm text-muted empty:mt-0">
        {data &&
          t.rich(data.reached_at ? "reached" : data.direction, {
            amount: () => <bdi className="font-semibold">{money(data.amount, data.currency)}</bdi>,
            date: data.reached_at
              ? format.dateTime(new Date(data.reached_at), { dateStyle: "medium" })
              : "",
          })}
      </p>
      {data && !data.reached_at ? (
        <Button
          variant="secondary"
          className="mt-3"
          busy={remove.isPending}
          onClick={() => remove.mutate()}
        >
          {t("remove")}
        </Button>
      ) : (
        <form onSubmit={onSubmit} className="mt-2 flex flex-wrap items-end gap-2">
          <div className="w-36">
            <TextField
              label={t("amount", { currency: today.currency })}
              name="target"
              type="number"
              min={0.01}
              max={9999999}
              step="any"
              required
              dir="ltr"
            />
          </div>
          <Button type="submit" variant="secondary" busy={save.isPending}>
            {t("save")}
          </Button>
        </form>
      )}
    </section>
  );
}
