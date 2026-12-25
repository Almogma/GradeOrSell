"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { api, unwrap, type NewSale, type Sales, type SaleSummary } from "@/lib/api/client";
import { useMoney } from "./describe";
import { conditions, currencies, grades, gradingCompanies } from "./options";
import { cardSales, cardsKey } from "./queries";

type Bucket = Pick<SaleSummary, "grading_company" | "grade" | "condition">;

/** Completed sales of exactly this printing, recorded by the user. */
export function SalesPanel({
  cardId,
  isSealed,
  currency,
}: {
  cardId: string;
  isSealed: boolean;
  currency: string;
}) {
  const t = useTranslations("sales");
  const sales = useQuery(cardSales(cardId));
  const [adding, setAdding] = useState(false);
  return (
    <section
      aria-labelledby="sales-title"
      className="mb-8 max-w-3xl rounded-xl border border-line bg-surface p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h2 id="sales-title" className="font-semibold">
            {t("title")}
          </h2>
          <p className="mt-1 text-sm text-muted">{t("intro")}</p>
        </div>
        <Button variant="secondary" onClick={() => setAdding(true)}>
          {t("record")}
        </Button>
      </div>
      {sales.isPending && <Skeleton className="mt-4 h-16" />}
      {sales.isError && <ErrorNotice error={sales.error} />}
      {sales.data && sales.data.items.length > 0 && (
        <>
          <Summaries sales={sales.data} isSealed={isSealed} />
          <SaleList cardId={cardId} sales={sales.data} isSealed={isSealed} />
        </>
      )}
      <Dialog open={adding} onOpenChange={setAdding} title={t("record")}>
        <SaleForm
          cardId={cardId}
          isSealed={isSealed}
          currency={currency}
          onDone={() => setAdding(false)}
        />
      </Dialog>
    </section>
  );
}

function useBucketName(isSealed: boolean) {
  const t = useTranslations();
  return ({ grading_company, grade, condition }: Bucket) => {
    if (isSealed) return t("cards.sealedItem");
    if (grading_company) return `${grading_company} ${grade}`;
    return `RAW · ${condition ? t(`conditions.${condition}`) : ""}`;
  };
}

function Summaries({ sales, isSealed }: { sales: Sales; isSealed: boolean }) {
  const t = useTranslations("sales");
  const format = useFormatter();
  const money = useMoney();
  const name = useBucketName(isSealed);
  return (
    <table className="mt-4 w-full text-sm">
      <thead className="text-muted">
        <tr>
          <th scope="col" className="pb-1 text-start font-semibold">
            {t("what")}
          </th>
          <th scope="col" className="pb-1 text-start font-semibold">
            {t("value")}
          </th>
          <th scope="col" className="pb-1 text-end font-semibold">
            {t("rangeAndNewest")}
          </th>
        </tr>
      </thead>
      <tbody>
        {sales.summaries.map((item) => (
          <tr
            key={[item.grading_company, item.grade, item.condition, item.currency].join()}
            className="border-t border-line align-top"
          >
            <th scope="row" className="py-2 pe-3 text-start font-semibold">
              <bdi>{name(item)}</bdi>
            </th>
            <td className="py-2 pe-3">
              {item.value ? (
                <>
                  <bdi className="font-semibold">{money(item.value, item.currency)}</bdi>{" "}
                  <span className="block text-muted">{t("medianOf", { count: item.recent })}</span>
                </>
              ) : (
                <span className="text-muted">{t("tooFew", { count: item.recent })}</span>
              )}
            </td>
            <td className="py-2 text-end">
              <bdi>{money(item.low, item.currency)}</bdi>
              {item.low !== item.high && (
                <>
                  {" – "}
                  <bdi>{money(item.high, item.currency)}</bdi>
                </>
              )}
              <span className="block text-muted">
                {format.dateTime(new Date(item.newest), { dateStyle: "medium", timeZone: "UTC" })}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function SaleList({
  cardId,
  sales,
  isSealed,
}: {
  cardId: string;
  sales: Sales;
  isSealed: boolean;
}) {
  const t = useTranslations("sales");
  const format = useFormatter();
  const money = useMoney();
  const name = useBucketName(isSealed);
  const refresh = useRefresh(cardId);
  const remove = useMutation({
    mutationFn: (sale_id: string) =>
      unwrap(
        api.DELETE("/api/v1/cards/{card_id}/sales/{sale_id}", {
          params: { path: { card_id: cardId, sale_id } },
        }),
      ),
    onSuccess: refresh,
  });
  return (
    <details className="mt-3 text-sm">
      <summary className="min-h-11 cursor-pointer content-center font-semibold">
        {t("all", { count: sales.items.length })}
      </summary>
      <ErrorNotice error={remove.error} />
      <ul className="divide-y divide-line">
        {sales.items.map((sale) => {
          const amount = money(sale.amount, sale.currency) ?? "";
          const date = format.dateTime(new Date(sale.sold_on), {
            dateStyle: "medium",
            timeZone: "UTC",
          });
          return (
            <li key={sale.id} className="flex items-center gap-3 py-1">
              <div className="min-w-0 flex-1">
                <bdi className="font-semibold">{amount}</bdi> · <bdi>{name(sale)}</bdi>
                <span className="block break-words text-muted">
                  {date} · {t(sale.kind)}
                  {(sale.url || sale.marketplace) && " · "}
                  {sale.url ? (
                    <a
                      href={sale.url}
                      target="_blank"
                      rel="noreferrer"
                      className="font-semibold text-action hover:underline"
                    >
                      <bdi>{sale.marketplace || new URL(sale.url).hostname}</bdi>
                    </a>
                  ) : (
                    <bdi>{sale.marketplace}</bdi>
                  )}
                </span>
              </div>
              <Button
                variant="quiet"
                className="size-11 shrink-0 px-0"
                aria-label={t("remove", { amount, date })}
                busy={remove.isPending && remove.variables === sale.id}
                onClick={() => remove.mutate(sale.id)}
              >
                <Trash2 size={17} aria-hidden="true" />
              </Button>
            </li>
          );
        })}
      </ul>
    </details>
  );
}

/** Sales can stand in for graded values, so everything that uses those is stale too. */
function useRefresh(cardId: string) {
  const client = useQueryClient();
  return async (sales: Sales) => {
    client.setQueryData(cardSales(cardId).queryKey, sales);
    await Promise.all(
      ["grading", "advice", "opportunities"].map((part) =>
        client.invalidateQueries({ queryKey: [...cardsKey, part] }),
      ),
    );
  };
}

const kinds = ["completed_sale", "auction_result", "best_offer_confirmed"] as const;

function SaleForm({
  cardId,
  isSealed,
  currency,
  onDone,
}: {
  cardId: string;
  isSealed: boolean;
  currency: string;
  onDone: () => void;
}) {
  const t = useTranslations();
  const refresh = useRefresh(cardId);
  const [company, setCompany] = useState("");
  const save = useMutation({
    mutationFn: (body: NewSale) =>
      unwrap(
        api.POST("/api/v1/cards/{card_id}/sales", { params: { path: { card_id: cardId } }, body }),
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
    // Every list value comes from the options, and the API checks it again.
    save.mutate({
      kind: text("kind") as NonNullable<NewSale["kind"]>,
      sold_on: text("sold_on"),
      amount: text("amount").replace(",", "."),
      currency: text("currency") as NewSale["currency"],
      grading_company: (company || null) as NonNullable<NewSale["grading_company"]> | null,
      grade: company ? text("grade") : null,
      condition: company
        ? null
        : ((text("condition") || "near_mint") as NonNullable<NewSale["condition"]>),
      marketplace: text("marketplace"),
      url: text("url"),
    });
  };
  return (
    <form onSubmit={onSubmit} className="grid gap-4" autoComplete="off">
      <p className="text-sm text-muted">{t("sales.onlyReal")}</p>
      <div className="grid grid-cols-2 gap-4">
        <TextField
          label={t("sales.amount")}
          name="amount"
          inputMode="decimal"
          pattern="\d{1,11}([.,]\d{1,4})?"
          dir="ltr"
          required
        />
        <SelectField label={t("cards.currency")} name="currency" defaultValue={currency}>
          {currencies.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </SelectField>
        <TextField label={t("sales.soldOn")} name="sold_on" type="date" required />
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
          <SelectField label={t("cards.grade")} name="grade">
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
      <TextField label={t("sales.marketplace")} name="marketplace" maxLength={80} />
      <TextField
        label={t("sales.url")}
        name="url"
        type="url"
        pattern="https?://.*"
        maxLength={1000}
        dir="ltr"
        hint={t("sales.urlHint")}
      />
      <ErrorNotice error={save.error} />
      <Button type="submit" busy={save.isPending}>
        {t("sales.save")}
      </Button>
    </form>
  );
}
