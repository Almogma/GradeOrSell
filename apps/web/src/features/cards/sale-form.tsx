"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { AMOUNT, plainAmount } from "@/lib/amounts";
import { api, unwrap, type CardInfo, type NewSale, type Sales } from "@/lib/api/client";
import type { SoldGrade } from "./ebay";
import { conditions, currencies, grades, gradingCompanies } from "./options";
import { cardSales, cardsKey } from "./queries";

/** How the form starts, so that only prices and dates are left to fill in. */
export type SaleStart = { currency: string; grade: SoldGrade; marketplace: string; rows: number };

/** Sales can stand in for graded values, so everything that uses those is stale too. */
export function useSalesRefresh(cardId: string) {
  const client = useQueryClient();
  return async (sales: Sales) => {
    client.setQueryData(cardSales(cardId).queryKey, sales);
    await Promise.all(
      ["grading", "advice", "opportunities", "graded-prices", "worth-grading", "worth-selling"].map(
        (part) => client.invalidateQueries({ queryKey: [...cardsKey, part] }),
      ),
    );
  };
}

const kinds = ["completed_sale", "auction_result", "best_offer_confirmed"] as const;

const MOST_AT_ONCE = 20;

/** One sale. After the first, a row without a price is left out. */
function SaleRow({ number }: { number: number }) {
  const t = useTranslations("sales");
  const [amount, setAmount] = useState("");
  const isNeeded = number === 1 || amount !== "";
  return (
    <fieldset className="grid grid-cols-2 gap-x-4 gap-y-2 border-t border-line pt-3">
      <legend className="sr-only">{t("saleNumber", { number })}</legend>
      <TextField
        label={t("amount")}
        name="amount"
        inputMode="decimal"
        pattern={AMOUNT}
        dir="ltr"
        value={amount}
        onChange={(event) => setAmount(event.target.value)}
        required={isNeeded}
      />
      <TextField label={t("soldOn")} name="sold_on" type="date" required={isNeeded} />
      <div className="col-span-2">
        <TextField
          label={t("url")}
          name="url"
          type="url"
          pattern="https?://.*"
          maxLength={1000}
          dir="ltr"
        />
      </div>
    </fieldset>
  );
}

/** One or more completed sales that the user found. */
export function SaleForm({
  cardId,
  card,
  start,
  onDone,
}: {
  cardId: string;
  card: CardInfo;
  start: SaleStart;
  onDone: () => void;
}) {
  const isSealed = card.kind === "sealed";
  const t = useTranslations();
  const refresh = useSalesRefresh(cardId);
  const [company, setCompany] = useState(start.grade?.company ?? "");
  const [rows, setRows] = useState(start.rows);
  const save = useMutation({
    mutationFn: (sales: NewSale[]) =>
      unwrap(
        api.POST("/api/v1/cards/{card_id}/sales/several", {
          params: { path: { card_id: cardId } },
          body: { sales },
        }),
      ),
    onSuccess: async (sales) => {
      await refresh(sales);
      onDone();
    },
  });
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const all = (name: string) => form.getAll(name).map((value) => String(value).trim());
    // Every list value comes from the options, and the API checks it again.
    const shared = {
      kind: text("kind") as NonNullable<NewSale["kind"]>,
      currency: text("currency") as NewSale["currency"],
      grading_company: (company || null) as NonNullable<NewSale["grading_company"]> | null,
      grade: company ? text("grade") : null,
      condition: company
        ? null
        : ((text("condition") || "near_mint") as NonNullable<NewSale["condition"]>),
      marketplace: text("marketplace"),
    };
    const [dates, links] = [all("sold_on"), all("url")];
    save.mutate(
      all("amount").flatMap((amount, row) =>
        amount
          ? [
              {
                ...shared,
                amount: plainAmount(amount),
                sold_on: dates[row] ?? "",
                url: links[row] ?? "",
              },
            ]
          : [],
      ),
    );
  };
  return (
    <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
      <p className="text-sm text-muted">{t("sales.onlyReal")}</p>
      {start.marketplace === "eBay" && (
        <p className="text-sm text-muted">
          {t("sales.ebayHint")}
          {card.artwork && card.artwork !== "Standard" && (
            <>
              {" "}
              {t("sales.sameArtwork")} <bdi className="font-semibold text-ink">{card.artwork}</bdi>
            </>
          )}
        </p>
      )}
      <div className="grid grid-cols-2 gap-4">
        <SelectField label={t("cards.currency")} name="currency" defaultValue={start.currency}>
          {currencies.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </SelectField>
        <SelectField label={t("sales.kind")} name="kind">
          {kinds.map((kind) => (
            <option key={kind} value={kind}>
              {t(`sales.${kind}`)}
            </option>
          ))}
        </SelectField>
        {!isSealed && (
          <SelectField
            label={t("cards.company")}
            value={company}
            onChange={(event) => setCompany(event.target.value)}
          >
            <option value="">{t("cards.notGraded")}</option>
            {gradingCompanies.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </SelectField>
        )}
        {!isSealed && company && (
          <SelectField label={t("cards.grade")} name="grade" defaultValue={start.grade?.grade}>
            {grades.map((grade) => (
              <option key={grade}>{grade}</option>
            ))}
          </SelectField>
        )}
        {!isSealed && !company && (
          <SelectField label={t("cards.condition")} name="condition">
            {conditions.map((condition) => (
              <option key={condition} value={condition}>
                {t(`conditions.${condition}`)}
              </option>
            ))}
          </SelectField>
        )}
      </div>
      <TextField
        label={t("sales.marketplace")}
        name="marketplace"
        maxLength={80}
        defaultValue={start.marketplace}
      />
      {Array.from({ length: rows }, (_, row) => (
        <SaleRow key={row} number={row + 1} />
      ))}
      <p className="text-sm text-muted">{t("sales.urlHint")}</p>
      {rows < MOST_AT_ONCE && (
        <Button variant="quiet" className="justify-self-start" onClick={() => setRows(rows + 1)}>
          <Plus size={17} aria-hidden="true" />
          {t("sales.another")}
        </Button>
      )}
      <ErrorNotice error={save.error} />
      <Button type="submit" busy={save.isPending}>
        {t("sales.save")}
      </Button>
    </form>
  );
}
