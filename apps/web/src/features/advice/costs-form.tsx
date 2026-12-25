"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import type { FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { currencies, gradingCompanies } from "@/features/cards/options";
import { cardsKey } from "@/features/cards/queries";
import { toFraction, toPercent } from "@/features/grading/form";
import { api, unwrap, type UsualCosts } from "@/lib/api/client";

const AMOUNT = "\\d{1,11}([.,]\\d{1,4})?";

/** What grading and selling usually cost, for every card without a scenario of its own. */
export function CostsForm({ costs, onDone }: { costs: UsualCosts; onDone: () => void }) {
  const t = useTranslations();
  const client = useQueryClient();
  const save = useMutation({
    mutationFn: (body: UsualCosts) => unwrap(api.PUT("/api/v1/grading-costs", { body })),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: cardsKey });
      onDone();
    },
  });
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name)).trim();
    const amount = (name: string) => text(name).replace(",", ".") || "0";
    // The lists hold only values that the API knows, and it checks them again.
    save.mutate({
      company: text("company") as NonNullable<UsualCosts["company"]>,
      currency: text("currency") as UsualCosts["currency"],
      grading_fee: amount("grading_fee"),
      shipping: amount("shipping"),
      other_costs: amount("other_costs"),
      selling_rate: toFraction(text("selling_rate")),
      selling_fixed: amount("selling_fixed"),
    });
  };
  const field = (
    name: "grading_fee" | "shipping" | "other_costs" | "selling_fixed" | "selling_rate",
    hint?: string,
  ) => (
    <TextField
      label={t(`grading.${name}`)}
      name={name}
      defaultValue={
        name === "selling_rate"
          ? toPercent(costs.selling_rate)
          : costs[name] === "0"
            ? ""
            : (costs[name] ?? "")
      }
      inputMode="decimal"
      pattern={name === "selling_rate" ? "\\d{1,2}([.,]\\d{1,4})?" : AMOUNT}
      required={name === "grading_fee"}
      dir="ltr"
      hint={hint}
    />
  );
  return (
    <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
      <p className="text-sm text-muted">{t("advice.costsIntro")}</p>
      <div className="grid grid-cols-2 gap-4">
        <SelectField label={t("cards.company")} name="company" defaultValue={costs.company}>
          {gradingCompanies.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </SelectField>
        <SelectField label={t("cards.currency")} name="currency" defaultValue={costs.currency}>
          {currencies.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </SelectField>
        {field("grading_fee")}
        {field("shipping", t("grading.shippingHint"))}
        {field("other_costs", t("grading.otherHint"))}
        {field("selling_rate", t("grading.sellingRateHint"))}
        {field("selling_fixed", t("grading.sellingFixedHint"))}
      </div>
      <ErrorNotice error={save.error} />
      <Button type="submit" busy={save.isPending}>
        {t("common.save")}
      </Button>
    </form>
  );
}
