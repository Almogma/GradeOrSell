"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Pager } from "@/components/ui/pager";
import { CardLine } from "@/features/cards/card-line";
import { EntryChooser } from "./entry-chooser";
import { Progress } from "./progress-note";
import { gradedSales } from "./queries";

const PER_PAGE = 10;

/** The printings whose entry at the source only a person can tell. */
export function GradedSalesView() {
  const t = useTranslations("gradedSales");
  const [wanted, setPage] = useState(1);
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
      <div className="mb-6 max-w-2xl">
        <h1 className="label-type text-3xl">{t("title")}</h1>
        <p className="mt-2 text-muted">{t("intro")}</p>
        {all.data?.is_on && <Progress progress={all.data.progress} />}
      </div>
      {error && <ErrorNotice error={error} />}
      {found.isPending && !error && <Skeleton className="h-80 max-w-3xl" />}
      {found.data && (
        <div className="max-w-3xl">
          {found.data.waiting.length === 0 && (
            <p className="rounded-xl border border-line bg-surface p-5">
              {t(found.data.is_on ? "nothingWaits" : "off")}
            </p>
          )}
          <ul className="grid gap-4">
            {found.data.waiting.map(({ card, result }) => (
              <li key={card.id} className="rounded-xl border border-line bg-surface p-5 text-sm">
                <Link href={`/cards/${card.id}`} className="mb-3 block text-base hover:underline">
                  <CardLine card={card} />
                </Link>
                {result.doubt && <p className="mb-3">{t("state_doubt")}</p>}
                <EntryChooser cardId={card.id} result={result} />
              </li>
            ))}
          </ul>
          {pages > 1 && <Pager page={page} pages={pages} onChange={setPage} />}
        </div>
      )}
    </>
  );
}
