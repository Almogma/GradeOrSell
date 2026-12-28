"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Pager } from "@/components/ui/pager";
import { CardLine } from "@/features/cards/card-line";
import { useMoney } from "@/features/cards/describe";
import { useSignedMoney } from "@/features/grading/result";
import type { SoldCard } from "@/lib/api/client";
import { SOLD_PER_PAGE, soldPage } from "./queries";
import { SoldResult } from "./result";

export function SoldView({ currency }: { currency: string }) {
  const t = useTranslations("selling");
  const money = useMoney();
  const signed = useSignedMoney(currency);
  const [page, setPage] = useState(1);
  const sold = useQuery(soldPage(page));
  return (
    <>
      <Link href="/cards" className="text-sm font-semibold text-action hover:underline">
        {t("back")}
      </Link>
      <h1 className="label-type mt-2 mb-6 text-3xl">{t("title")}</h1>
      {sold.isPending && <Skeleton className="h-96 max-w-3xl" />}
      {sold.isError && <ErrorNotice error={sold.error} onRetry={() => void sold.refetch()} />}
      {sold.data?.copies === 0 && <p className="max-w-prose text-muted">{t("empty")}</p>}
      {sold.data && sold.data.copies > 0 && (
        <div className="max-w-3xl">
          <dl className="mb-6 grid gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-2">
            <div className="bg-surface p-5">
              <dt className="text-sm text-muted">{t("profit")}</dt>
              <dd className="text-2xl font-semibold">
                <bdi>{signed(sold.data.profit) ?? t("unknown")}</bdi>
              </dd>
              {sold.data.counted < sold.data.copies && (
                <dd className="mt-1 text-sm text-muted">
                  {t("counted", { counted: sold.data.counted, copies: sold.data.copies })}
                </dd>
              )}
            </div>
            <div className="bg-surface p-5">
              <dt className="text-sm text-muted">{t("proceeds")}</dt>
              <dd className="text-2xl font-semibold">
                <bdi>{money(sold.data.proceeds, currency) ?? t("unknown")}</bdi>
              </dd>
              <dd className="mt-1 text-sm text-muted">
                {t("copies", { count: sold.data.copies })}
              </dd>
            </div>
          </dl>
          <ul className="divide-y divide-line rounded-xl border border-line bg-surface">
            {sold.data.items.map((item) => (
              <SoldRow key={item.card.id} item={item} currency={currency} />
            ))}
          </ul>
          <Pager
            page={page}
            pages={Math.ceil(sold.data.copies / SOLD_PER_PAGE)}
            onChange={setPage}
          />
        </div>
      )}
    </>
  );
}

function SoldRow({ item, currency }: { item: SoldCard; currency: string }) {
  const format = useFormatter();
  const money = useMoney();
  return (
    <li>
      <Link
        href={`/cards/${item.card.id}`}
        className="grid gap-2 px-5 py-4 hover:bg-raised sm:grid-cols-[1fr_auto] sm:gap-6"
      >
        <CardLine card={item.card} />
        <span className="sm:text-end">
          <span className="block">
            <SoldResult result={item.result} currency={currency} />
          </span>
          <span className="block text-sm text-muted">
            <bdi>{money(item.price, item.currency)}</bdi>
            {" · "}
            {format.dateTime(new Date(item.sold_on), { dateStyle: "medium", timeZone: "UTC" })}
          </span>
        </span>
      </Link>
    </li>
  );
}
