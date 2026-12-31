"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, Search } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { type FormEvent, type ReactNode, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Empty } from "@/components/ui/empty";
import { TextField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { useMoney } from "@/features/cards/describe";
import { Figure, PrintingName } from "@/features/intelligence/printing";
import { api, unwrap } from "@/lib/api/client";
import {
  type MarketCard,
  marketCards,
  type PriceNow,
  type Watch,
  watchKey,
  watchlist,
} from "./queries";
import { WatchButton } from "./watch-button";

/** Prices that the user waits for, of any card of the market. */
export function WatchlistView() {
  const t = useTranslations("watchlist");
  const found = useQuery(watchlist);
  return (
    <>
      <PageHeader title={t("title")} intro={t("intro")} />
      <div className="grid gap-4">
        <Finder currency={found.data?.currency ?? "USD"} />
        {found.isPending && <Skeleton className="h-72" />}
        {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
        {found.data?.items.length === 0 && (
          <Empty icon={Eye} title={t("empty")}>
            {t("emptyNote")}
          </Empty>
        )}
        {Boolean(found.data?.items.length) && found.data && (
          <Panel
            title={t("watched")}
            note={t("watchedNote", { count: found.data.items.length, most: found.data.most })}
            flush
          >
            <ul className="@container divide-y divide-line border-t border-line">
              {found.data.items.map((item) => (
                <Row key={item.id} item={item} />
              ))}
            </ul>
          </Panel>
        )}
      </div>
    </>
  );
}

function Finder({ currency }: { currency: string }) {
  const t = useTranslations("watchlist");
  const [words, setWords] = useState("");
  const found = useQuery(marketCards(words));
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setWords(String(new FormData(event.currentTarget).get("words")).trim());
  };
  return (
    <section aria-label={t("search")} className="panel">
      <form role="search" onSubmit={onSubmit} className="flex items-end gap-2 p-4">
        <div className="max-w-md flex-1">
          <TextField
            label={t("search")}
            placeholder={t("searchHint")}
            name="words"
            type="search"
            minLength={2}
            maxLength={100}
            required
          />
        </div>
        <Button type="submit" variant="secondary" busy={found.isFetching}>
          <Search size={14} aria-hidden="true" />
          {t("find")}
        </Button>
      </form>
      <ErrorNotice error={found.error} />
      <div aria-live="polite">
        {found.data?.length === 0 && <p className="px-4 pb-4 text-sm text-muted">{t("none")}</p>}
        {Boolean(found.data?.length) && (
          <ul
            aria-label={t("results")}
            className="@container max-h-[28rem] divide-y divide-line overflow-y-auto border-t border-line"
          >
            {found.data?.map((card) => (
              <FoundCard key={card.printing.id} card={card} currency={currency} />
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}

const line =
  "grid items-center gap-x-6 gap-y-3 px-4 py-3 @min-[44rem]:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_auto]";

function FoundCard({
  card: { printing, raw, ten },
  currency,
}: {
  card: MarketCard;
  currency: string;
}) {
  const t = useTranslations("watchlist");
  return (
    <li className={line}>
      <PrintingName printing={printing} />
      <dl className="grid grid-cols-2 gap-4 text-sm">
        <Figure label={t("raw")}>
          <Today now={raw} currency={currency} />
        </Figure>
        <Figure label={t("ten")}>
          <Today now={ten} currency={currency} />
        </Figure>
      </dl>
      <WatchButton card={printing} prices={{ raw, "10": ten }} currency={currency} />
    </li>
  );
}

function Row({ item }: { item: Watch }) {
  const t = useTranslations("watchlist");
  const format = useFormatter();
  const money = useMoney();
  const client = useQueryClient();
  const { printing, currency } = item;
  const grade = t(item.grade === "10" ? "ten" : "raw");
  const amount = money(item.amount, currency) ?? "";
  const remove = useMutation({
    mutationFn: () =>
      unwrap(
        api.DELETE("/api/v1/watchlist/{watch_id}", { params: { path: { watch_id: item.id } } }),
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: watchKey }),
  });
  return (
    <li className={line}>
      <PrintingName printing={printing}>
        <p className="mt-1">
          <Badge tone={item.reached_at ? "good" : undefined}>
            {item.reached_at
              ? t("reached", {
                  date: format.dateTime(new Date(item.reached_at), { dateStyle: "medium" }),
                  amount: `${grade} ${amount}`,
                })
              : t(`waits_${item.direction}`, { grade, amount })}
          </Badge>
        </p>
      </PrintingName>
      <dl className="text-sm">
        <Figure label={`${t("now")}, ${grade}`}>
          <Today now={item.now} currency={currency} isUnknown={item.is_unknown} />
        </Figure>
      </dl>
      <div>
        <Button
          variant="secondary"
          aria-label={t("stopOf", { name: printing.name, grade })}
          busy={remove.isPending}
          onClick={() => remove.mutate()}
        >
          {t("stop")}
        </Button>
        <ErrorNotice error={remove.error} />
      </div>
    </li>
  );
}

function Today({
  now,
  currency,
  isUnknown,
}: {
  now: PriceNow | null;
  currency: string;
  isUnknown?: boolean;
}): ReactNode {
  const format = useFormatter();
  const t = useTranslations("watchlist");
  const money = useMoney();
  if (!now) return <span className="text-muted">{t(isUnknown ? "noSales" : "notKnown")}</span>;
  return (
    <>
      <bdi>{money(now.amount, currency)}</bdi>
      <span className="block text-xs text-muted">
        {now.sales === null ? t("byMarket") : t("bySales", { count: now.sales })}
        {now.last_sold_on &&
          ` ${t("lastSold", {
            date: format.dateTime(new Date(now.last_sold_on), {
              dateStyle: "medium",
              timeZone: "UTC",
            }),
          })}`}
        {!now.is_sure && ` ${t("notSure")}`}
      </span>
    </>
  );
}
