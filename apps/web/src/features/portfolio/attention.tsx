"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronRight } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useReasons, Verdict } from "@/features/advice/describe";
import { noFilters as anyAdvice, toAddress as toAdvice } from "@/features/advice/filters";
import { opportunities } from "@/features/advice/queries";
import { unreadAlerts } from "@/features/alerts/queries";
import { CardLine } from "@/features/cards/card-line";
import { worthGrading } from "@/features/graded-sales/queries";
import { submissionList } from "@/features/submissions/queries";
import type { Opportunity, Submission } from "@/lib/api/client";
import { away, isLate, promising } from "./attention-rules";

const MOST_SHOWN = 3;

/** What to act on, each with its reason and a way to get there. Nothing when all is quiet. */
export function Attention() {
  const t = useTranslations("attention");
  const alerts = useQuery(unreadAlerts);
  const advice = useQuery(opportunities(anyAdvice));
  const submissions = useQuery(submissionList);
  const worth = useQuery(worthGrading({ game: "", sort: "return" }));
  const count = advice.data?.counts ?? {};
  const inAdvice = (category: typeof anyAdvice.category) => toAdvice({ ...anyAdvice, category });
  const sent = away(submissions.data ?? []);
  const late = sent.filter((item: Submission) => isLate(item, new Date()));
  const lines = [
    { key: "alerts", count: alerts.data?.count ?? 0, href: "/alerts" },
    { key: "late", count: late.length, href: "/submissions" },
    { key: "worth", count: worth.data?.copies ?? 0, href: "/worth-grading" },
    {
      key: "candidates",
      count: (count.strong_grade ?? 0) + (count.grade ?? 0),
      // One list cannot show two kinds of advice, and the best come first in all of them.
      href: count.strong_grade ? inAdvice("strong_grade") : inAdvice("grade"),
    },
    { key: "inspect", count: count.inspect ?? 0, href: inAdvice("inspect") },
    { key: "sell", count: count.sell_raw ?? 0, href: inAdvice("sell_raw") },
    { key: "away", count: sent.length - late.length, href: "/submissions" },
    { key: "missing", count: count.insufficient_data ?? 0, href: "/graded-prices?state=unknown" },
  ] as const;
  const shown = lines.filter((line) => line.count > 0);
  const best = promising(advice.data?.items ?? []).slice(0, MOST_SHOWN);
  if (shown.length === 0) return null;
  return (
    <section aria-labelledby="attention-title" className="mb-8">
      <h2 id="attention-title" className="label-type mb-4 text-xl">
        {t("title")}
      </h2>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
          {shown.map((line) => (
            <li key={line.key}>
              <Link
                href={line.href}
                className="flex min-h-12 items-center justify-between gap-3 px-5 py-3 hover:bg-raised"
              >
                {t(line.key, { count: line.count })}
                <ChevronRight
                  size={18}
                  aria-hidden="true"
                  className="shrink-0 text-muted rtl:-scale-x-100"
                />
              </Link>
            </li>
          ))}
        </ul>
        {best.length > 0 && (
          <div className="overflow-hidden rounded-xl border border-line bg-surface">
            <h3 className="px-5 pt-4 pb-2 font-semibold">{t("best")}</h3>
            <ul className="divide-y divide-line">
              {best.map((item) => (
                <Promising key={item.card.id} item={item} />
              ))}
            </ul>
          </div>
        )}
      </div>
    </section>
  );
}

function Promising({ item: { card, result } }: { item: Opportunity }) {
  const reasons = useReasons(result.currency);
  return (
    <li>
      <Link href={`/cards/${card.id}`} className="block px-5 py-3 hover:bg-raised">
        <CardLine card={card} />
        <span className="mt-1 block text-sm">
          <Verdict category={result.advice.category} />. {reasons(result.advice)[0]}
        </span>
      </Link>
    </li>
  );
}
