"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCheck } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Empty } from "@/components/ui/empty";
import { LoadError, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Pager } from "@/components/ui/pager";
import { CardLine } from "@/features/cards/card-line";
import { Progress } from "./progress-note";
import { gradedSales } from "./queries";
import { QuickChoice } from "./quick-choice";

const PER_PAGE = 10;

/** The printings whose entry at the source only a person can tell. */
export function GradedSalesView() {
  const t = useTranslations("gradedSales");
  const [wanted, setPage] = useState(1);
  const [last, setLast] = useState<{ cardId: string; card: string; entry: string }>();
  const all = useQuery(gradedSales(0));
  const pages = Math.max(1, Math.ceil((all.data?.progress.review ?? 0) / PER_PAGE));
  // The list gets shorter with each choice.
  const page = Math.min(wanted, pages);
  const found = useQuery({
    ...gradedSales(PER_PAGE, (page - 1) * PER_PAGE),
    enabled: all.isSuccess,
  });
  const error = all.error ?? found.error;
  return (
    <>
      <PageHeader
        title={t("title")}
        intro={t("intro")}
        crumbs={[{ href: "/graded-prices", label: t("back") }]}
      />
      {all.data?.is_on && (
        <div className="mb-4 text-sm">
          <Progress progress={all.data.progress} />
        </div>
      )}
      {error && <LoadError error={error} />}
      {found.isPending && !error && <Skeleton className="h-80" />}
      {found.data && (
        <div>
          {found.data.waiting.length === 0 && (
            <Empty icon={CheckCheck} title={t(found.data.is_on ? "nothingWaits" : "off")} />
          )}
          {found.data.waiting.length > 0 && <p className="mb-4 text-sm">{t("press")}</p>}
          <div role="status" className="mb-4 text-sm empty:hidden">
            {last && (
              <>
                {t.rich("chosen", {
                  card: () => <bdi className="font-medium">{last.card}</bdi>,
                  entry: () => <bdi className="font-medium">{last.entry}</bdi>,
                })}{" "}
                <Link href={`/cards/${last.cardId}`} className="text-action hover:underline">
                  {t("change_chosen")}
                </Link>
              </>
            )}
          </div>
          <ul className="grid items-start gap-4 xl:grid-cols-2 3xl:grid-cols-3">
            {found.data.waiting.map(({ card, result }) => (
              <li key={card.id} className="panel p-4 text-sm">
                <Link href={`/cards/${card.id}`} className="mb-3 block text-base hover:underline">
                  <CardLine card={card} />
                </Link>
                {result.doubt && <p className="mb-3">{t("state_doubt")}</p>}
                <QuickChoice
                  cardId={card.id}
                  game={card.card.game}
                  result={result}
                  onChosen={(entry) =>
                    setLast({
                      cardId: card.id,
                      card: `${card.card.name} ${card.card.number}`,
                      entry: entry ?? t("noneOfThese"),
                    })
                  }
                />
              </li>
            ))}
          </ul>
          {pages > 1 && <Pager page={page} pages={pages} onChange={setPage} />}
        </div>
      )}
    </>
  );
}
