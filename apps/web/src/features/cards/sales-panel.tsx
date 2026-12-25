"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Plus, Trash2 } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import {
  api,
  unwrap,
  type CardInfo,
  type NewSale,
  type Sales,
  type SaleSummary,
} from "@/lib/api/client";
import { ConfidenceNote } from "./confidence";
import { useMoney } from "./describe";
import { soldSearchUrl, type SoldGrade } from "./ebay";
import { conditions, currencies, grades, gradingCompanies } from "./options";
import { cardSales, cardsKey } from "./queries";
import { SaleChart } from "./sale-chart";
import { bucketKey } from "./sale-points";

type Bucket = Pick<SaleSummary, "grading_company" | "grade" | "condition">;

/** How the form starts, so that only prices and dates are left to fill in. */
type Start = { currency: string; grade: SoldGrade; marketplace: string; rows: number };

/** Completed sales of exactly this printing, recorded by the user. */
export function SalesPanel({
  cardId,
  card,
  currency,
}: {
  cardId: string;
  card: CardInfo;
  currency: string;
}) {
  const isSealed = card.kind === "sealed";
  const t = useTranslations("sales");
  const sales = useQuery(cardSales(cardId));
  const [adding, setAdding] = useState<Start | null>(null);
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
        <Button
          variant="secondary"
          onClick={() => setAdding({ currency, grade: null, marketplace: "", rows: 1 })}
        >
          {t("record")}
        </Button>
      </div>
      <EbayLinks
        card={card}
        onOpen={(grade) =>
          // Three sales are the fewest that make a value. eBay.com sells in dollars.
          setAdding({ currency: "USD", grade, marketplace: "eBay", rows: 3 })
        }
      />
      {sales.isPending && <Skeleton className="mt-4 h-16" />}
      {sales.isError && <ErrorNotice error={sales.error} />}
      {sales.data && sales.data.items.length > 0 && (
        <>
          <Summaries sales={sales.data} isSealed={isSealed} />
          <SaleList cardId={cardId} sales={sales.data} isSealed={isSealed} />
        </>
      )}
      <Dialog
        open={adding !== null}
        onOpenChange={(open) => !open && setAdding(null)}
        title={t("record")}
      >
        {adding && (
          <SaleForm cardId={cardId} card={card} start={adding} onDone={() => setAdding(null)} />
        )}
      </Dialog>
    </section>
  );
}

const searches: { label: string; grade: SoldGrade }[] = [
  { label: "PSA 10", grade: { company: "PSA", grade: "10" } },
  { label: "PSA 9", grade: { company: "PSA", grade: "9" } },
  { label: "RAW", grade: null },
];

/** Opens the search in a new tab, and the form that waits for its results in this one. */
function EbayLinks({ card, onOpen }: { card: CardInfo; onOpen: (grade: SoldGrade) => void }) {
  const t = useTranslations("sales");
  const shown = card.kind === "sealed" ? [{ label: t("soldItems"), grade: null }] : searches;
  return (
    <div className="mt-4 flex flex-wrap items-center gap-2 text-sm">
      <span className="text-muted">{t("onEbay")}</span>
      {shown.map(({ label, grade }) => (
        <a
          key={label}
          href={soldSearchUrl(card, grade)}
          target="_blank"
          rel="noreferrer"
          onClick={() => onOpen(grade)}
          className="inline-flex min-h-11 items-center gap-1.5 rounded-md border border-control px-3 font-semibold hover:bg-raised"
        >
          <bdi>{label}</bdi>
          <ExternalLink size={15} aria-hidden="true" />
        </a>
      ))}
    </div>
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
    <>
      <SaleChart sales={sales} name={name} />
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
            <tr key={bucketKey(item)} className="border-t border-line align-top">
              <th scope="row" className="py-2 pe-3 text-start font-semibold">
                <bdi>{name(item)}</bdi>
              </th>
              <td className="py-2 pe-3">
                {item.value ? (
                  <>
                    <bdi className="font-semibold">{money(item.value, item.currency)}</bdi>{" "}
                    <span className="block text-muted">
                      {t("medianOf", { count: item.recent })}
                    </span>
                    {item.average && (
                      <span className="block text-muted">
                        {t.rich("average", {
                          amount: () => <bdi>{money(item.average, item.currency)}</bdi>,
                        })}
                      </span>
                    )}
                  </>
                ) : (
                  <span className="text-muted">{t("tooFew", { count: item.recent })}</span>
                )}
                {item.confidence && (
                  <span className="block text-muted">
                    <ConfidenceNote confidence={item.confidence} />
                  </span>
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
                <span className="block text-muted">
                  {t("lastQuarter", { count: item.last_quarter })}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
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
                  {sale.is_unusual && (
                    <span className="font-semibold text-ink"> · {t("unusual")}</span>
                  )}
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
        pattern="\d{1,11}([.,]\d{1,4})?"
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

function SaleForm({
  cardId,
  card,
  start,
  onDone,
}: {
  cardId: string;
  card: CardInfo;
  start: Start;
  onDone: () => void;
}) {
  const isSealed = card.kind === "sealed";
  const t = useTranslations();
  const refresh = useRefresh(cardId);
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
                amount: amount.replace(",", "."),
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
