"use client";

import { useMutation } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { AMOUNT, plainAmount } from "@/lib/amounts";
import { api, unwrap, type SharedValues } from "@/lib/api/client";
import { conditions, currencies } from "./options";

/** What several copies have in common. An empty field changes nothing. */
export function BulkForm({ ids, onDone }: { ids: string[]; onDone: () => Promise<void> }) {
  const t = useTranslations();
  const [filled, setFilled] = useState<Partial<Record<keyof SharedValues, string>>>({});
  const save = useMutation({
    mutationFn: (change: SharedValues) =>
      unwrap(api.POST("/api/v1/cards/change", { body: { ids, change } })),
    onSuccess: onDone,
  });
  const field = (name: keyof SharedValues) => ({
    name,
    value: filled[name] ?? "",
    onChange: (event: { target: { value: string } }) =>
      setFilled({ ...filled, [name]: event.target.value }),
  });
  const change = Object.fromEntries(
    Object.entries(filled)
      .map(([name, value]) => [name, value.trim()] as const)
      .filter(([, value]) => value !== "")
      .map(([name, value]) => [
        name,
        name === "price" || name === "expenses" ? plainAmount(value) : value,
      ]),
  );
  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    // Every list value comes from the options, and the API checks all of it.
    save.mutate(change as SharedValues);
  };
  return (
    <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
      <p className="text-sm text-muted">{t("cards.bulkIntro")}</p>
      <SelectField label={t("cards.condition")} {...field("condition")}>
        <option value="">{t("cards.unchanged")}</option>
        {conditions.map((condition) => (
          <option key={condition} value={condition}>
            {t(`conditions.${condition}`)}
          </option>
        ))}
      </SelectField>
      <div className="grid grid-cols-2 gap-4">
        <TextField
          label={t("cards.price")}
          hint={t("cards.eachCopy")}
          inputMode="decimal"
          pattern={AMOUNT}
          dir="ltr"
          {...field("price")}
        />
        <TextField
          label={t("cards.expenses")}
          hint={t("cards.eachCopy")}
          inputMode="decimal"
          pattern={AMOUNT}
          dir="ltr"
          {...field("expenses")}
        />
        <SelectField
          label={t("cards.currency")}
          required={Boolean(change.price ?? change.expenses)}
          {...field("currency")}
        >
          <option value="">{t("cards.unchanged")}</option>
          {currencies.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </SelectField>
        <TextField label={t("cards.acquiredOn")} type="date" {...field("acquired_on")} />
      </div>
      <TextField label={t("cards.source")} maxLength={160} {...field("source")} />
      <ErrorNotice error={save.error} />
      <Button type="submit" busy={save.isPending} disabled={Object.keys(change).length === 0}>
        {t("cards.bulkSave", { count: ids.length })}
      </Button>
    </form>
  );
}
