"use client";

import { useQuery } from "@tanstack/react-query";
import { HandCoins } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Delta } from "@/components/ui/delta";
import { Empty } from "@/components/ui/empty";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Pager } from "@/components/ui/pager";
import { Stat, StatStrip } from "@/components/ui/stat";
import { CardLine } from "@/features/cards/card-line";
import { useMoney } from "@/features/cards/describe";
import type { SoldCard } from "@/lib/api/client";
import { SOLD_PER_PAGE, soldPage } from "./queries";
import { SoldResult } from "./result";

export function SoldView({ currency }: { currency: string }) {
  const t = useTranslations("selling");
  const money = useMoney();
  const [page, setPage] = useState(1);
  const sold = useQuery(soldPage(page));
  const { data } = sold;
  return (
    <>
      <PageHeader title={t("title")} intro={t("intro")} />
      {sold.isPending && <Skeleton className="h-96" />}
      {sold.isError && <ErrorNotice error={sold.error} onRetry={() => void sold.refetch()} />}
      {data?.copies === 0 && <Empty icon={HandCoins} title={t("empty")} />}
      {data && data.copies > 0 && (
        <div className="grid gap-4">
          <StatStrip className="sm:grid-cols-3">
            <Stat
              label={t("profit")}
              value={
                data.profit ? (
                  <Delta amount={Number(data.profit)} currency={currency} />
                ) : (
                  t("unknown")
                )
              }
              note={
                data.counted < data.copies &&
                t("counted", { counted: data.counted, copies: data.copies })
              }
            />
            <Stat
              label={t("proceeds")}
              value={<bdi>{money(data.proceeds, currency) ?? t("unknown")}</bdi>}
            />
            <Stat label={t("soldCount")} value={data.copies} />
          </StatStrip>
          <div className="panel">
            <table className="w-full text-sm">
              <caption className="sr-only">{t("title")}</caption>
              <thead>
                <tr className="bg-raised text-xs text-muted *:px-2 *:py-2 *:font-medium">
                  <th scope="col" className="rounded-ss-xl ps-4! text-start">
                    {t("item")}
                  </th>
                  <th scope="col" className="text-end max-sm:hidden">
                    {t("soldOn")}
                  </th>
                  <th scope="col" className="text-end max-sm:hidden">
                    {t("price")}
                  </th>
                  <th scope="col" className="rounded-se-xl pe-4! text-end">
                    {t("profit")}
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((item) => (
                  <SoldRow key={item.card.id} item={item} currency={currency} />
                ))}
              </tbody>
            </table>
          </div>
          <Pager page={page} pages={Math.ceil(data.copies / SOLD_PER_PAGE)} onChange={setPage} />
        </div>
      )}
    </>
  );
}

function SoldRow({ item, currency }: { item: SoldCard; currency: string }) {
  const format = useFormatter();
  const money = useMoney();
  const price = <bdi>{money(item.price, item.currency)}</bdi>;
  const day = format.dateTime(new Date(item.sold_on), { dateStyle: "medium", timeZone: "UTC" });
  return (
    <tr className="relative border-t border-line transition-colors *:px-2 *:py-1.5 hover:bg-raised">
      <th scope="row" className="ps-4! text-start font-normal">
        <Link href={`/cards/${item.card.id}`} className="after:absolute after:inset-0">
          <CardLine card={item.card} />
        </Link>
      </th>
      <td className="text-end whitespace-nowrap text-muted max-sm:hidden">{day}</td>
      <td className="text-end max-sm:hidden">{price}</td>
      <td className="pe-4! text-end">
        <SoldResult result={item.result} currency={currency} />
        <span className="block text-xs text-muted sm:hidden">
          {price} · {day}
        </span>
      </td>
    </tr>
  );
}
