"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { currencies } from "@/features/cards/options";
import { cardsKey } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type NewDisposal = components["schemas"]["NewDisposal"];

const AMOUNT = "\\d{1,11}([.,]\\d{1,4})?";

/** As the user's calendar has it, which can be a day away from UTC. */
const today = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
};

/** Records a sale that already happened. Nothing is offered or sold from here. */
export function SellButton({
  ids,
  currency,
  onSold,
}: {
  ids: string[];
  currency: string;
  onSold?: () => void;
}) {
  const t = useTranslations("selling");
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="secondary" onClick={() => setOpen(true)}>
        {t("sold")}
      </Button>
      <Dialog
        open={open}
        onOpenChange={setOpen}
        title={t("formTitle", { count: ids.length })}
        description={t("formIntro")}
      >
        <SellForm
          ids={ids}
          currency={currency}
          onDone={() => {
            setOpen(false);
            onSold?.();
          }}
        />
      </Dialog>
    </>
  );
}

function SellForm({
  ids,
  currency,
  onDone,
}: {
  ids: string[];
  currency: string;
  onDone: () => void;
}) {
  const t = useTranslations("selling");
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (body: NewDisposal) => unwrap(api.POST("/api/v1/sold", { body })),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: cardsKey });
      onDone();
    },
  });
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name)).trim();
    save.mutate({
      ids,
      sold_on: text("sold_on"),
      price: text("price").replace(",", "."),
      fees: text("fees").replace(",", ".") || "0",
      // The options are the currencies that the API knows.
      currency: text("currency") as NewDisposal["currency"],
      sold_to: text("sold_to"),
    });
  };
  const each = ids.length > 1 ? t("each") : undefined;
  return (
    <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
      <div className="grid grid-cols-2 gap-4">
        <TextField
          label={t("price")}
          name="price"
          inputMode="decimal"
          pattern={AMOUNT}
          dir="ltr"
          hint={each}
          required
        />
        <SelectField label={t("currency")} name="currency" defaultValue={currency}>
          {currencies.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </SelectField>
        <TextField
          label={t("fees")}
          name="fees"
          inputMode="decimal"
          pattern={AMOUNT}
          dir="ltr"
          hint={each ?? t("feesHint")}
        />
        <TextField label={t("soldOn")} name="sold_on" type="date" defaultValue={today()} required />
      </div>
      <TextField label={t("soldTo")} name="sold_to" maxLength={160} hint={t("optional")} />
      <ErrorNotice error={save.error} />
      <Button type="submit" busy={save.isPending}>
        {t("save")}
      </Button>
    </form>
  );
}
