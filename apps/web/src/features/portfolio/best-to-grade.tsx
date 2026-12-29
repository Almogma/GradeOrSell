"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import type { ReactNode } from "react";
import { Delta } from "@/components/ui/delta";
import { Skeleton } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { Verdict } from "@/features/advice/describe";
import { noFilters } from "@/features/advice/filters";
import { opportunities } from "@/features/advice/queries";
import { CardPicture } from "@/features/cards/picture";
import { isGainShown } from "@/features/graded-sales/gain";
import { worthGrading } from "@/features/graded-sales/queries";
import type { Card, GradePrice } from "@/lib/api/client";
import { promising } from "./attention-rules";

const MOST = 5;

/** The few cards that are most worth sending, and what they are expected to bring. */
export function BestToGrade() {
  const t = useTranslations("portfolio");
  const format = useFormatter();
  const worth = useQuery(worthGrading({ game: "", sort: "return" }));
  const advice = useQuery(opportunities(noFilters));
  if (!worth.data || !advice.data) {
    return worth.isError || advice.isError ? null : <Skeleton className="h-72" />;
  }
  const rows = worth.data.items
    .slice(0, MOST)
    .map(({ price, verdict, average, average_return, shares }) => ({
      card: price.card,
      note: shares
        ? t("chanceOfTen", {
            share: format.number(Number(shares.ten), {
              style: "percent",
              maximumFractionDigits: 0,
            }),
          })
        : t(verdict === "safe" ? "atNine" : "atTen", { company: price.company }),
      value:
        average && shares ? (
          <Delta
            amount={Number(average)}
            fraction={average_return === null ? undefined : Number(average_return)}
            currency={price.currency}
          />
        ) : (
          <AtGrade grade={price.prices[verdict === "safe" ? 1 : 0]} currency={price.currency} />
        ),
    }));
  // Before any percentage is known, the rules can already know something from the user's odds.
  const others = promising(advice.data.items)
    .slice(0, MOST)
    .map(({ card, result }) => ({
      card,
      note: <Verdict category={result.advice.category} />,
      value: result.advice.expectation && (
        <Delta amount={Number(result.advice.expectation.versus_raw)} currency={result.currency} />
      ),
    }));
  const shown = rows.length > 0 ? rows : others;
  if (shown.length === 0) return null;
  return (
    <Panel
      title={t("best")}
      note={t("bestNote")}
      flush
      actions={
        <Link
          href={rows.length > 0 ? "/worth-grading" : "/opportunities"}
          className="text-sm font-medium text-action hover:underline"
        >
          {t("showAll")}
        </Link>
      }
    >
      <ul className="divide-y divide-line border-t border-line">
        {shown.map((row) => (
          <Row key={row.card.id} {...row} />
        ))}
      </ul>
    </Panel>
  );
}

/** What one grade would bring. Grey, because the chance of getting it is not known. */
function AtGrade({ grade, currency }: { grade: GradePrice | undefined; currency: string }) {
  if (!grade?.versus_raw || !isGainShown(grade)) return null;
  return <Delta amount={Number(grade.versus_raw)} currency={currency} isUnsure />;
}

function Row({ card: item, note, value }: { card: Card; note: ReactNode; value: ReactNode }) {
  return (
    <li>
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
          <span className="block truncate text-xs text-muted">{note}</span>
        </span>
        <span className="shrink-0 text-end text-sm">{value}</span>
      </Link>
    </li>
  );
}
