"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import type { FormEvent } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Pager } from "@/components/ui/pager";
import { UsualCostsButton } from "@/features/advice/usual-costs-button";
import { CardLine } from "@/features/cards/card-line";
import { useMoney } from "@/features/cards/describe";
import { gameList } from "@/features/cards/queries";
import { useSignedMoney } from "@/features/grading/result";
import { currentChoices, replaceAddress } from "@/lib/address";
import type { GradePrice, GradedPriceRow } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import {
  noFilters,
  PAGE_SIZE,
  parseFilters,
  sorts,
  states,
  toAddress,
  type PriceFilters,
} from "./price-filters";
import { ProgressNote } from "./progress-note";
import { gradedPrices } from "./queries";
import { Attribution } from "./sources";

/** Every ungraded card with what its top grades sell for. Nobody has to look anything up. */
export function GradedPricesView() {
  const t = useTranslations("gradedPrices");
  const filters = parseFilters(useSearchParams());
  const found = useQuery(gradedPrices(filters));
  const show = (change: Partial<PriceFilters>) =>
    replaceAddress(toAddress({ ...parseFilters(currentChoices()), page: 1, ...change }), {
      toTop: "page" in change,
    });
  const counts: Partial<Record<GradedPriceRow["state"], number>> = found.data?.counts ?? {};
  const unknown = counts.unknown ?? 0;
  const pays = (counts.pays_at_9 ?? 0) + (counts.pays_at_10 ?? 0);
  const mayPay = counts.may_pay ?? 0;
  const all = pays + mayPay + unknown + (counts.does_not_pay ?? 0);
  const rows = found.data?.items ?? [];

  return (
    <>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl min-w-0">
          <h1 className="label-type text-3xl">{t("title")}</h1>
          <p className="mt-2 text-muted">{t("intro")}</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <UsualCostsButton />
          <ButtonLink href="/worth-grading">{t("onlyWorth")}</ButtonLink>
        </div>
      </div>
      <ProgressNote />
      <Filters
        key={filters.q}
        filters={filters}
        counts={{ pays, may_pay: mayPay, unknown, does_not_pay: counts.does_not_pay ?? 0 }}
        onChange={show}
      />
      {found.isPending && <Skeleton className="h-96" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data && (
        <>
          <p className="mb-3 text-sm text-muted" role="status">
            {t("summary", { known: all - unknown, all, pays, mayPay })}
          </p>
          {rows.length === 0 ? (
            <div className="flex flex-wrap items-center gap-4 py-8">
              <p className="text-muted">{t("empty")}</p>
              {toAddress(filters) !== toAddress(noFilters) && (
                <Button variant="secondary" onClick={() => show(noFilters)}>
                  {t("clear")}
                </Button>
              )}
            </div>
          ) : (
            <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
              {rows.map((row) => (
                <Row key={row.card.id} row={row} />
              ))}
            </ul>
          )}
          <Attribution keys={rows.flatMap((row) => row.prices.map((price) => price.source))} />
          <Pager
            page={filters.page}
            pages={Math.ceil(found.data.total / PAGE_SIZE)}
            onChange={(page) => show({ page })}
          />
        </>
      )}
    </>
  );
}

function Filters({
  filters,
  counts,
  onChange,
}: {
  filters: PriceFilters;
  counts: Record<(typeof states)[number], number>;
  onChange: (change: Partial<PriceFilters>) => void;
}) {
  const t = useTranslations();
  const games = useQuery(gameList);
  const search = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onChange({ q: String(new FormData(event.currentTarget).get("q")).trim() });
  };
  return (
    <div className="mb-5 grid grid-cols-2 items-end gap-3 lg:grid-cols-4">
      <SelectField
        label={t("gradedPrices.show")}
        value={filters.state}
        onChange={(event) => onChange({ state: event.target.value as PriceFilters["state"] })}
      >
        <option value="">{t("gradedPrices.all")}</option>
        {states.map((state) => (
          <option key={state} value={state}>
            {t("gradedPrices.option", {
              name: t(`gradedPrices.show_${state}`),
              count: counts[state],
            })}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("cards.sort")}
        value={filters.sort}
        onChange={(event) => onChange({ sort: event.target.value as PriceFilters["sort"] })}
      >
        {sorts.map((sort) => (
          <option key={sort} value={sort}>
            {t(`gradedPrices.sort_${sort}`)}
          </option>
        ))}
      </SelectField>
      <SelectField
        label={t("cards.game")}
        value={filters.game}
        onChange={(event) => onChange({ game: event.target.value })}
      >
        <option value="">{t("cards.allGames")}</option>
        {games.data?.map(({ slug, name }) => (
          <option key={slug} value={slug}>
            {name}
          </option>
        ))}
      </SelectField>
      <form role="search" onSubmit={search} autoComplete="off">
        <TextField
          label={t("gradedPrices.search")}
          name="q"
          type="search"
          defaultValue={filters.q}
        />
      </form>
    </div>
  );
}

function Row({ row }: { row: GradedPriceRow }) {
  const t = useTranslations("gradedPrices");
  const money = useMoney();
  const { card, company, currency, state, why } = row;
  const [ten, nine] = row.prices;
  const raw = money(row.raw_value, currency);
  const needed = money(row.needed, currency);
  return (
    <li>
      <Link
        href={`/cards/${card.id}`}
        className="grid gap-x-6 gap-y-3 px-4 py-3 hover:bg-raised lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:items-center"
      >
        <span className="min-w-0">
          <CardLine card={card} />
        </span>
        <span className="min-w-0">
          <span className="grid grid-cols-3 gap-3 text-sm">
            <span className="min-w-0">
              <span className="block text-muted">{t("raw")}</span>
              <span className="block text-base font-semibold break-words">
                {raw ? <bdi>{raw}</bdi> : t("none")}
              </span>
              {row.copies > 1 && (
                <span className="block text-muted">{t("copies", { count: row.copies })}</span>
              )}
            </span>
            {nine && <Price price={nine} company={company} currency={currency} />}
            {ten && <Price price={ten} company={company} currency={currency} />}
          </span>
          <span className="mt-2 block text-sm">
            <span
              className={cn(
                "font-semibold",
                state === "pays_at_9" || state === "pays_at_10" ? "text-good" : "text-muted",
              )}
            >
              {t(`state_${state}`, { company })}
            </span>
            {state === "unknown" && why && <> {t(`why_${why}`)}</>}
            {(state === "unknown" || state === "does_not_pay") && needed && (
              <span className="text-muted">
                {" "}
                {t.rich("needed", {
                  grade: () => <bdi>{`${company} ${ten?.grade}`}</bdi>,
                  amount: () => <bdi>{needed}</bdi>,
                })}
              </span>
            )}
          </span>
        </span>
      </Link>
    </li>
  );
}

function Price({
  price,
  company,
  currency,
}: {
  price: GradePrice;
  company: string;
  currency: string;
}) {
  const t = useTranslations("gradedPrices");
  const format = useFormatter();
  const money = useMoney();
  const signed = useSignedMoney(currency);
  const doubt = useTranslations("confidence");
  const { value, low, high, sales, days, newest, versus_raw } = price;
  const doubts = price.confidence?.doubts ?? [];
  const range =
    low !== high ? `${money(low, currency)}–${money(high, currency)}` : money(low, currency);
  const gain = value === null ? undefined : signed(versus_raw);
  return (
    <span className="min-w-0">
      <span className="block text-muted">
        <bdi>{`${company} ${price.grade}`}</bdi>
      </span>
      <span className={cn("block break-words", value ? "text-base font-semibold" : "text-muted")}>
        {value ? <bdi>{money(value, currency)}</bdi> : low ? <bdi>{range}</bdi> : t("none")}
      </span>
      {gain && (
        <span
          className={cn(
            "block",
            Number(versus_raw) > 0 && doubts.length === 0 ? "text-good" : "text-muted",
          )}
        >
          <span className="sr-only">{t("afterCosts")}: </span>
          <bdi>{gain}</bdi>
        </span>
      )}
      {sales > 0 && (
        <span className="block text-muted">
          {newest
            ? t("salesUntil", {
                count: sales,
                date: format.dateTime(new Date(newest), { day: "numeric", month: "short" }),
              })
            : t("salesIn", { count: sales, days: days ?? 0 })}
        </span>
      )}
      {doubts.length > 0 && (
        <span className="block font-semibold text-ink">
          {t("notSure", { why: doubts.map((item) => doubt(item)).join(", ") })}
        </span>
      )}
    </span>
  );
}
