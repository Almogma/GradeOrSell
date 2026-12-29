"use client";

import { useQuery } from "@tanstack/react-query";
import { CircleCheck, CircleHelp, CircleX, type LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useMoney } from "@/features/cards/describe";
import type { WorthRow } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { Comparison, usePercent } from "./comparison";
import { cardWorth } from "./queries";
import { Attribution } from "./sources";

const looks: Record<WorthRow["verdict"], { icon: LucideIcon; color: string }> = {
  safe: { icon: CircleCheck, color: "text-good" },
  likely: { icon: CircleCheck, color: "text-good" },
  promising: { icon: CircleHelp, color: "text-ink" },
  no_shares: { icon: CircleHelp, color: "text-ink" },
  unsure: { icon: CircleHelp, color: "text-ink" },
  unlikely: { icon: CircleX, color: "text-danger" },
  does_not_pay: { icon: CircleX, color: "text-danger" },
  unknown: { icon: CircleHelp, color: "text-muted" },
};

/** Raw, a 9 and a 10 of one card, side by side, and in one line what follows from them. */
export function WorthPanel({ cardId }: { cardId: string }) {
  const t = useTranslations("worthGrading");
  const found = useQuery(cardWorth(cardId));
  if (found.isPending) return <Skeleton className="h-64" />;
  if (found.isError) return <ErrorNotice error={found.error} />;
  const { price, verdict, shares, cost } = found.data;
  const { icon: Icon, color } = looks[verdict];
  return (
    <section aria-labelledby="worth-title" className="grid gap-4">
      <h2
        id="worth-title"
        className={cn("label-type flex items-start gap-2 text-lg sm:text-xl", color)}
      >
        <Icon size={24} className="mt-0.5 shrink-0" aria-hidden="true" />
        <span className="min-w-0">
          {t(`verdict_${verdict}`, { company: price.company })}
          <Needed row={found.data} />
        </span>
      </h2>
      <Comparison price={price} shares={shares} size="large" />
      <Stake row={found.data} />
      {cost === null && <p className="text-sm text-muted">{t("costUnknown")}</p>}
      <Attribution keys={price.prices.map(({ source }) => source)} />
    </section>
  );
}

/** What a card needs to pay, where that is not in the tiles. */
function Needed({ row: { price, needed_share, verdict } }: { row: WorthRow }) {
  const t = useTranslations();
  const money = useMoney();
  const percent = usePercent();
  const [ten] = price.prices;
  const needed = money(price.needed, price.currency);
  const isShort = verdict === "unknown" || verdict === "does_not_pay";
  return (
    <span className="mt-0.5 block font-sans text-sm font-normal tracking-normal text-muted [font-stretch:100%]">
      {verdict === "unknown" && price.why && <>{t(`gradedPrices.why_${price.why}`)} </>}
      {isShort &&
        needed &&
        t.rich("gradedPrices.needed", {
          grade: () => <bdi>{`${price.company} ${ten?.grade}`}</bdi>,
          amount: () => <bdi>{needed}</bdi>,
        })}
      {needed_share &&
        t.rich("worthGrading.needed", { share: () => <bdi>{percent(needed_share)}</bdi> })}
    </span>
  );
}

/** What the percentages are of, as a sum that can be checked. */
function Stake({ row: { price, cost } }: { row: WorthRow }) {
  const t = useTranslations("worthGrading");
  const money = useMoney();
  if (price.raw_net === null || cost === null) return null;
  const total = String(Math.max(Number(price.raw_net), 0) + Number(cost));
  return (
    <p className="text-sm text-muted">
      {t.rich("stake", {
        raw: () => <bdi>{money(price.raw_net, price.currency)}</bdi>,
        cost: () => <bdi>{money(cost, price.currency)}</bdi>,
        total: () => <bdi className="font-semibold text-ink">{money(total, price.currency)}</bdi>,
        link: (text) => (
          <a href="#grading-title" className="font-semibold text-action hover:underline">
            {text}
          </a>
        ),
      })}
    </p>
  );
}
