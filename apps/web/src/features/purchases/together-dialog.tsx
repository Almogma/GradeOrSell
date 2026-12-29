"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useEffect, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { Segmented } from "@/components/ui/segmented";
import { useMoney } from "@/features/cards/describe";
import { currencies } from "@/features/cards/options";
import { api, unwrap } from "@/lib/api/client";
import { toAmount } from "./amounts";
import { purchasePreview, type NewPurchase } from "./queries";

type Props = {
  ids: string[];
  currency: string;
  /** Without these copies, which have no value to divide by. */
  onLeaveOut: (ids: string[]) => void;
  onDone: (copies: number) => void;
};

/** One amount for everything that was bought at once, divided between the copies. */
export function TogetherDialog({
  open,
  onOpenChange,
  ...props
}: Props & { open: boolean; onOpenChange: (open: boolean) => void }) {
  const t = useTranslations("purchases");
  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={t("togetherTitle", { count: props.ids.length })}
      description={t("togetherIntro")}
    >
      <TogetherForm {...props} />
    </Dialog>
  );
}

function TogetherForm({ ids, currency, onLeaveOut, onDone }: Props) {
  const t = useTranslations("purchases");
  const money = useMoney();
  const [total, setTotal] = useState("");
  const [paidIn, setPaidIn] = useState(currency);
  const [method, setMethod] = useState<NewPurchase["method"]>("value");
  const [isWrong, setWrong] = useState(false);
  const amount = toAmount(total);
  const settled = useSettled(amount ?? "0");
  const terms = {
    ids,
    // The options are the currencies that the API knows.
    currency: paidIn as NewPurchase["currency"],
    method,
    source: "",
  };
  // Also without an amount, to say at once which copies have no value.
  const preview = useQuery(purchasePreview({ ...terms, total: settled }));
  const save = useMutation({
    mutationFn: (body: NewPurchase) => unwrap(api.POST("/api/v1/purchases", { body })),
    onSuccess: () => onDone(ids.length),
  });
  const without = method === "value" ? (preview.data?.without_value ?? []) : [];
  const isBlocked = without.length > 0;
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setWrong(amount === null);
    if (amount === null || isBlocked) return;
    const form = new FormData(event.currentTarget);
    save.mutate({
      ...terms,
      total: amount,
      acquired_on: String(form.get("acquired_on")) || null,
      source: String(form.get("source")).trim(),
    });
  };
  const { lowest, highest, examples = [] } = preview.data ?? {};
  return (
    <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
      <div className="grid grid-cols-2 gap-4">
        <TextField
          label={t("total")}
          hint={t("totalHint")}
          error={isWrong && amount === null ? t("wrongAmount") : undefined}
          value={total}
          onChange={(event) => setTotal(event.target.value)}
          inputMode="decimal"
          maxLength={20}
          dir="ltr"
          required
        />
        <SelectField
          label={t("currency")}
          value={paidIn}
          onChange={(event) => setPaidIn(event.target.value)}
        >
          {currencies.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </SelectField>
        <TextField label={t("acquiredOn")} name="acquired_on" type="date" hint={t("optional")} />
        <TextField label={t("source")} name="source" maxLength={160} hint={t("optional")} />
      </div>
      <div className="grid justify-items-start gap-1.5">
        <p className="text-xs font-medium">{t("method")}</p>
        <Segmented
          label={t("method")}
          value={method}
          onChange={setMethod}
          options={[
            { value: "value", label: t("byValue") },
            { value: "equal", label: t("equally") },
          ]}
        />
        <p className="text-xs text-muted">
          {t(method === "value" ? "byValueHint" : "equallyHint")}
        </p>
      </div>
      {isBlocked && (
        <div role="alert" className="grid gap-2 rounded-md bg-warn-soft px-3 py-2.5 text-sm">
          <p>{t("withoutValue", { count: without.length })}</p>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => setMethod("equal")}>
              {t("splitEqually")}
            </Button>
            {without.length < ids.length && (
              <Button variant="secondary" onClick={() => onLeaveOut(without)}>
                {t("leaveOut", { count: without.length })}
              </Button>
            )}
          </div>
        </div>
      )}
      {amount !== null && lowest && highest && (
        <div className="rounded-md bg-raised px-3 py-2.5 text-sm" aria-live="polite">
          <p className="font-medium">
            {lowest === highest
              ? t.rich("eachGets", { amount: () => <bdi>{money(lowest, paidIn)}</bdi> })
              : t.rich("eachBetween", {
                  lowest: () => <bdi>{money(lowest, paidIn)}</bdi>,
                  highest: () => <bdi>{money(highest, paidIn)}</bdi>,
                })}
          </p>
          {lowest !== highest && (
            <ul className="mt-1 text-xs text-muted">
              {examples.map((example, index) => (
                <li key={index} className="flex justify-between gap-3">
                  <bdi className="wrap-anywhere">
                    {example.name} {example.number}
                  </bdi>
                  <bdi>{money(example.amount, paidIn)}</bdi>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      <ErrorNotice error={save.error ?? preview.error} />
      <Button type="submit" busy={save.isPending} disabled={isBlocked}>
        {t("saveTogether", { count: ids.length })}
      </Button>
    </form>
  );
}

/** The value once it has not changed for a moment, so that not every key asks the server. */
function useSettled(value: string): string {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), 250);
    return () => clearTimeout(timer);
  }, [value]);
  return settled;
}
