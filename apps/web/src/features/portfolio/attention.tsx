"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Bell,
  CalendarClock,
  ChevronRight,
  CircleDollarSign,
  CircleHelp,
  Clock,
  ListChecks,
  RefreshCwOff,
  ScanSearch,
  Sparkles,
  TrendingUp,
  Truck,
} from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { Skeleton } from "@/components/ui/notice";
import { Panel } from "@/components/ui/panel";
import { noFilters as anyAdvice, toAddress as toAdvice } from "@/features/advice/filters";
import { opportunities } from "@/features/advice/queries";
import { unreadAlerts } from "@/features/alerts/queries";
import { noFilters as anyCard, toAddress as toCards } from "@/features/cards/filters";
import { worthGrading } from "@/features/graded-sales/queries";
import { submissionList } from "@/features/submissions/queries";
import type { Portfolio, Submission } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { away, isLate } from "./attention-rules";

/** What to act on, each with its reason and a way to get there. Nothing when all is quiet. */
export function Attention({ portfolio }: { portfolio: Portfolio | undefined }) {
  const t = useTranslations("attention");
  const alerts = useQuery(unreadAlerts);
  const advice = useQuery(opportunities(anyAdvice));
  const submissions = useQuery(submissionList);
  const worth = useQuery(worthGrading({ game: "", sort: "return" }));
  const count = advice.data?.counts ?? {};
  const inAdvice = (category: typeof anyAdvice.category) => toAdvice({ ...anyAdvice, category });
  const sent = away(submissions.data ?? []);
  const late = sent.filter((item: Submission) => isLate(item, new Date()));
  // Without a source nothing has a price, and there is nothing to do about it here.
  const unpriced = portfolio?.source
    ? portfolio.copies - portfolio.graded - portfolio.priced - portfolio.review
    : 0;
  const lines = [
    { key: "alerts", icon: Bell, isUrgent: true, count: alerts.data?.count ?? 0, href: "/alerts" },
    { key: "late", icon: Clock, isUrgent: true, count: late.length, href: "/submissions" },
    {
      key: "worth",
      icon: TrendingUp,
      isUrgent: false,
      count: worth.data?.copies ?? 0,
      href: "/worth-grading",
    },
    {
      key: "candidates",
      icon: Sparkles,
      isUrgent: false,
      count: (count.strong_grade ?? 0) + (count.grade ?? 0),
      // One list cannot show two kinds of advice, and the best come first in all of them.
      href: count.strong_grade ? inAdvice("strong_grade") : inAdvice("grade"),
    },
    {
      key: "inspect",
      icon: ScanSearch,
      isUrgent: false,
      count: count.inspect ?? 0,
      href: inAdvice("inspect"),
    },
    {
      key: "sell",
      icon: CircleDollarSign,
      isUrgent: false,
      count: count.sell_raw ?? 0,
      href: inAdvice("sell_raw"),
    },
    {
      key: "away",
      icon: Truck,
      isUrgent: false,
      count: sent.length - late.length,
      href: "/submissions",
    },
    {
      key: "missing",
      icon: CircleHelp,
      isUrgent: false,
      count: count.insufficient_data ?? 0,
      href: "/graded-prices?state=unknown",
    },
    {
      key: "review",
      icon: ListChecks,
      isUrgent: true,
      count: portfolio?.review ?? 0,
      href: toCards({ ...anyCard, price: "review" }),
    },
    {
      key: "stale",
      icon: CalendarClock,
      isUrgent: false,
      count: portfolio?.stale ?? 0,
      href: toCards({ ...anyCard, price: "stale" }),
    },
    {
      key: "unpriced",
      icon: RefreshCwOff,
      isUrgent: false,
      count: unpriced,
      href: toCards({ ...anyCard, price: "missing" }),
    },
  ] as const;
  const shown = lines.filter((line) => line.count > 0);
  const isWaiting = !portfolio || [alerts, advice, submissions, worth].some((one) => one.isPending);
  if (shown.length === 0) return isWaiting ? <Skeleton className="h-72" /> : null;
  return (
    <Panel title={t("title")} flush>
      <ul className="divide-y divide-line border-t border-line">
        {shown.map((line) => (
          <li key={line.key}>
            <Link
              href={line.href}
              className="flex min-h-8 items-center gap-2.5 px-4 py-1.5 text-sm hover:bg-raised pointer-coarse:min-h-control"
            >
              <line.icon
                size={16}
                strokeWidth={1.75}
                aria-hidden="true"
                className={cn("shrink-0", line.isUrgent ? "text-warn" : "text-muted")}
              />
              <span className="min-w-0 flex-1">{t(line.key, { count: line.count })}</span>
              <ChevronRight
                size={15}
                aria-hidden="true"
                className="shrink-0 text-muted rtl:-scale-x-100"
              />
            </Link>
          </li>
        ))}
        {isWaiting && (
          <li className="px-4 py-2" aria-hidden="true">
            <Skeleton className="h-4" />
          </li>
        )}
      </ul>
    </Panel>
  );
}
