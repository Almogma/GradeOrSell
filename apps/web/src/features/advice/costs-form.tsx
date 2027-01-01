"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { currencies, gradingCompanies } from "@/features/cards/options";
import { cardsKey } from "@/features/cards/queries";
import { hasPriceList, toFee, toFraction, toPercent } from "@/features/grading/form";
import { BulkField, PriceListTable } from "@/features/grading/price-list";
import { AMOUNT, plainAmount } from "@/lib/amounts";
import { api, unwrap, type UsualCosts } from "@/lib/api/client";

/** What grading and selling usually cost, for every card without a scenario of its own. */
export function CostsForm({ costs, onDone }: { costs: UsualCosts; onDone: () => void }) {
  const t = useTranslations();
  const client = useQueryClient();
  const [company, setCompany] = useState(costs.company ?? "PSA");
  const isListed = hasPriceList(company);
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
    const amount = (name: string) => plainAmount(text(name)) || "0";
    // The lists hold only values that the API knows, and it checks them again.
    save.mutate({
      company,
      currency: text("currency") as UsualCosts["currency"],
      ...toFee(company, text("grading_fee")),
      has_bulk: form.has("has_bulk"),
      sending: amount("sending"),
      shipping: amount("shipping"),
      other_costs: amount("other_costs"),
      selling_rate: toFraction(text("selling_rate")),
      selling_fixed: amount("selling_fixed"),
    });
  };
  const field = (
    name: "grading_fee" | "sending" | "shipping" | "other_costs" | "selling_fixed" | "selling_rate",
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
      required={name === "grading_fee" && !isListed}
      dir="ltr"
      hint={hint}
    />
  );
  return (
    <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
      <p className="text-sm text-muted">{t("advice.costsIntro")}</p>
      <div className="grid grid-cols-2 gap-4">
        <SelectField
          label={t("cards.company")}
          name="company"
          value={company}
          onChange={(event) => setCompany(event.target.value as typeof company)}
        >
          {gradingCompanies.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </SelectField>
        <SelectField label={t("cards.currency")} name="currency" defaultValue={costs.currency}>
          {currencies.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </SelectField>
        {field("grading_fee", isListed ? t("fees.empty") : undefined)}
        {field("sending", t("fees.sendingHint"))}
        {field("shipping", t("fees.shippingHint"))}
        {field("other_costs", t("fees.otherHint"))}
        {field("selling_rate", t("fees.sellingHint"))}
        {field("selling_fixed", t("grading.sellingFixedHint"))}
      </div>
      {isListed && (
        <>
          <BulkField name="has_bulk" defaultChecked={costs.has_bulk} />
          <PriceListTable />
        </>
      )}
      <ErrorNotice error={save.error} />
      <Button type="submit" busy={save.isPending}>
        {t("common.save")}
      </Button>
    </form>
  );
}
