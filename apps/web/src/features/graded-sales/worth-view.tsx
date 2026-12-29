"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { ButtonLink } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { UsualCostsButton } from "@/features/advice/usual-costs-button";
import { CardLine } from "@/features/cards/card-line";
import { useMoney } from "@/features/cards/describe";
import { useSignedMoney } from "@/features/grading/result";
import type { GradePrice, WorthRow } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { worthGrading, type WorthFilters } from "./queries";
import { Attribution } from "./sources";

const sorts = ["return", "gain"] as const satisfies WorthFilters["sort"][];
const groups = ["safe", "likely", "promising"] as const satisfies WorthRow["verdict"][];
/** Why a card is not here, with the place that shows more about it. */
const left = [
  { key: "no_shares", href: "/graded-prices?state=pays" },
  { key: "unsure", href: "/graded-prices?state=may_pay" },
  { key: "unlikely", href: "/graded-prices?state=pays" },
  { key: "unknown", href: "/graded-prices?state=unknown" },
] as const;

/** Only what is worth sending. Everything else is one line at the end. */
export function WorthView() {
  const t = useTranslations("worthGrading");
  const money = useMoney();
  const [sort, setSort] = useState<WorthFilters["sort"]>("return");
  const found = useQuery(worthGrading({ game: "", sort }));
  const rows = found.data?.items ?? [];
  const counts: Partial<Record<WorthRow["verdict"], number>> = found.data?.counts ?? {};

  return (
    <>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-2xl min-w-0">
          <h1 className="label-type text-3xl">{t("title")}</h1>
          <p className="mt-2 text-muted">{t("intro")}</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <UsualCostsButton />
          <ButtonLink href="/graded-prices">{t("allPrices")}</ButtonLink>
        </div>
      </div>
      {found.isPending && <Skeleton className="h-96" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data && (
        <>
          {rows.length === 0 ? (
            <p className="py-6 text-muted">{t("empty")}</p>
          ) : (
            <>
              <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
                <div className="max-w-2xl min-w-0 basis-96">
                  <p className="text-lg font-semibold" role="status">
                    {t.rich("summary", {
                      copies: found.data.copies,
                      cost: () => <bdi>{money(found.data.cost, found.data.currency) ?? "–"}</bdi>,
                    })}
                  </p>
                  <p className="mt-1 text-sm text-muted">{t("included")}</p>
                  <p className="mt-1 text-sm text-muted">{t("sharesNote")}</p>
                </div>
                <SelectField
                  label={t("sort")}
                  value={sort}
                  onChange={(event) => setSort(event.target.value as typeof sort)}
                >
                  {sorts.map((name) => (
                    <option key={name} value={name}>
                      {t(`sort_${name}`)}
                    </option>
                  ))}
                </SelectField>
              </div>
              {groups.map((group) => (
                <Group
                  key={group}
                  name={group}
                  rows={rows.filter((row) => row.verdict === group)}
                />
              ))}
              <p className="text-sm text-muted">{t("assumed")}</p>
              <Attribution
                keys={rows.flatMap((row) => row.price.prices.map((price) => price.source))}
              />
            </>
          )}
          <Left counts={counts} />
        </>
      )}
    </>
  );
}

function Group({ name, rows }: { name: (typeof groups)[number]; rows: WorthRow[] }) {
  const t = useTranslations("worthGrading");
  if (rows.length === 0) return null;
  return (
    <section aria-labelledby={`worth-${name}`} className="mb-8">
      <h2 id={`worth-${name}`} className="label-type text-xl">
        {t(name)} <bdi className="font-normal text-muted">({rows.length})</bdi>
      </h2>
      <p className="mt-1 mb-3 text-sm text-muted">{t(`${name}Hint`)}</p>
      <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
        {rows.map((row) => (
          <Row key={row.price.card.id} row={row} />
        ))}
      </ul>
    </section>
  );
}

function Row({ row }: { row: WorthRow }) {
  const t = useTranslations("worthGrading");
  const prices = useTranslations("gradedPrices");
  const money = useMoney();
  const percent = usePercent();
  const { price, shares, average, average_return, needed_share, cost } = row;
  const signed = useSignedMoney(price.currency);
  const [ten, nine] = price.prices;
  return (
    <li>
      <Link
        href={`/cards/${price.card.id}`}
        className="grid gap-x-6 gap-y-3 px-4 py-4 hover:bg-raised lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:items-center"
      >
        <span className="min-w-0">
          <CardLine card={price.card} />
          <span className="mt-2 block text-sm text-muted">
            {t("raw")} <bdi>{money(price.raw_value, price.currency)}</bdi> · {t("cost")}{" "}
            <bdi>{money(cost, price.currency)}</bdi>
            {price.copies > 1 && <> · {prices("copies", { count: price.copies })}</>}
          </span>
        </span>
        <span className="min-w-0">
          <span className="grid grid-cols-3 gap-3 text-sm">
            <Figure label={t("average")}>
              {average ? (
                <>
                  <span className="block text-base font-semibold break-words text-good">
                    <bdi>{signed(average)}</bdi>
                  </span>
                  {average_return && (
                    <span className="block font-semibold">
                      {t.rich("averageReturn", {
                        rate: () => <bdi>{percent(average_return)}</bdi>,
                      })}
                    </span>
                  )}
                </>
              ) : (
                <span className="block text-muted">–</span>
              )}
            </Figure>
            {ten && (
              <Grade
                price={ten}
                company={price.company}
                currency={price.currency}
                share={shares?.ten}
              />
            )}
            {nine && (
              <Grade
                price={nine}
                company={price.company}
                currency={price.currency}
                share={shares?.nine}
              />
            )}
          </span>
          <span className="mt-2 block text-sm text-muted">
            {shares ? (
              <>
                {t("graded", { count: shares.graded })}
                {" · "}
                {t.rich("lower", { share: () => <bdi>{percent(shares.lower)}</bdi> })}
              </>
            ) : (
              t("noShares")
            )}
            {needed_share && (
              <> · {t.rich("needed", { share: () => <bdi>{percent(needed_share)}</bdi> })}</>
            )}
          </span>
        </span>
      </Link>
    </li>
  );
}

function Figure({ label, children }: { label: ReactNode; children: ReactNode }) {
  return (
    <span className="min-w-0">
      <span className="block text-muted">{label}</span>
      {children}
    </span>
  );
}

/** What this grade leaves, how often it is given, and what it sells for. */
function Grade({
  price,
  company,
  currency,
  share,
}: {
  price: GradePrice;
  company: string;
  currency: string;
  share: string | undefined;
}) {
  const t = useTranslations("worthGrading");
  const prices = useTranslations("gradedPrices");
  const money = useMoney();
  const percent = usePercent();
  const signed = useSignedMoney(currency);
  const gain = signed(price.versus_raw);
  const isSure = !price.confidence?.doubts.length;
  return (
    <Figure label={<bdi>{`${company} ${price.grade}`}</bdi>}>
      {gain ? (
        <span
          className={cn(
            "block text-base font-semibold break-words",
            Number(price.versus_raw) > 0 ? "text-good" : "text-danger",
          )}
        >
          <span className="sr-only">{prices("afterCosts")}: </span>
          <bdi>{gain}</bdi>
        </span>
      ) : (
        <span className="block text-base text-muted">{t("noPrice")}</span>
      )}
      {share && (
        <span className="block">
          {t.rich("ofCopies", { share: () => <bdi>{percent(share)}</bdi> })}
        </span>
      )}
      {price.value && (
        <span className="block text-muted">
          {!isSure && <>{t("notSure")} · </>}
          {t.rich("sellsFor", { price: () => <bdi>{money(price.value, currency)}</bdi> })}
        </span>
      )}
    </Figure>
  );
}

function Left({ counts }: { counts: Partial<Record<WorthRow["verdict"], number>> }) {
  const t = useTranslations("worthGrading");
  const shown = left.filter(({ key }) => counts[key]);
  if (shown.length === 0) return null;
  return (
    <section aria-labelledby="worth-left" className="mt-8">
      <h2 id="worth-left" className="mb-2 font-semibold">
        {t("left")}
      </h2>
      <ul className="text-sm text-muted">
        {shown.map(({ key, href }) => (
          <li key={key}>
            {t(`left_${key}`, { count: counts[key] ?? 0 })}{" "}
            <Link
              href={href}
              aria-label={`${t("show")}: ${t(`left_${key}`, { count: counts[key] ?? 0 })}`}
              className="inline-block min-h-11 content-center text-ink underline"
            >
              {t("show")}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

function usePercent() {
  const format = useFormatter();
  return (fraction: string) =>
    format.number(Number(fraction), { style: "percent", maximumFractionDigits: 0 });
}
