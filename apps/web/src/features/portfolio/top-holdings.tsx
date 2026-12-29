"use client";

import { queryOptions, useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { useCopyState, useMoney } from "@/features/cards/describe";
import { noFilters, toAddress, toQuery, type CardFilters } from "@/features/cards/filters";
import { CardPicture } from "@/features/cards/picture";
import { cardsKey, type Part } from "@/features/cards/queries";
import { api, unwrap } from "@/lib/api/client";

const MOST = 5;

/** The same cards as a list in the collection. */
const listOf = ({ game, collection, state }: Part): CardFilters => ({
  ...noFilters,
  game: game ?? "",
  collection: collection ?? "",
  state: state ?? "",
  sort: "value",
});

const top = (part: Part) =>
  queryOptions({
    queryKey: [...cardsKey, "top", part],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/cards", {
          params: {
            query: { ...toQuery({ ...listOf(part), price: "priced" }), limit: MOST },
          },
        }),
      ),
    placeholderData: (previous) => previous,
  });

/** The cards that are worth the most, by estimate. */
export function TopHoldings({ part }: { part: Part }) {
  const t = useTranslations("portfolio");
  const found = useQuery(top(part));
  const money = useMoney();
  const state = useCopyState();
  if (found.isError) return <ErrorNotice error={found.error} />;
  if (!found.data) return <Skeleton className="h-72" />;
  return (
    <Panel
      title={t("holdings")}
      note={t("byEstimate")}
      flush
      actions={
        <Link
          href={toAddress(listOf(part))}
          className="text-sm font-medium text-action hover:underline"
        >
          {t("showAll")}
        </Link>
      }
    >
      <ul className="divide-y divide-line border-t border-line">
        {found.data.items.map((item) => (
          <li key={item.id}>
            <Link
              href={`/cards/${item.id}`}
              className="flex items-center gap-3 px-4 py-1.5 hover:bg-raised"
            >
              <span className="w-7 shrink-0">
                <CardPicture item={item} size="tiny" />
              </span>
              <span className="min-w-0 flex-1">
                <span className="cut-end block truncate text-sm font-medium">
                  <bdi>{item.card.name}</bdi>{" "}
                  <bdi className="font-normal text-muted">{item.card.number}</bdi>
                </span>
                <span className="block truncate text-xs text-muted">
                  <bdi>{state(item)}</bdi>
                </span>
              </span>
              <bdi className="shrink-0 text-sm font-semibold">
                {money(item.estimate?.amount, item.estimate?.currency)}
              </bdi>
            </Link>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
