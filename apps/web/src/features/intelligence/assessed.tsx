"use client";

import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Delta } from "@/components/ui/delta";
import { useMoney } from "@/features/cards/describe";
import { evidenceOf, Figure, PrintingName, usePercent } from "./printing";
import type { Assessed, Closed, GradingRange } from "./queries";
import { reasonsOf, toneOf, type Status } from "./standing";

const FIRST = 5;

export function StatusBadge({ status }: { status: Status }) {
  const t = useTranslations("intelligence");
  return <Badge tone={toneOf[status]}>{t(`status_${status}`)}</Badge>;
}

export function Reasons({ closed }: { closed: Closed[] }) {
  const t = useTranslations("intelligence");
  const reasons = reasonsOf(closed);
  if (reasons.length === 0) return null;
  return (
    <p className="text-xs text-pretty text-muted">
      {t("notAdvised")} {reasons.map((reason) => t(`reason_${reason}`)).join(" ")}
    </p>
  );
}

/** The first few, and the others behind a button. */
export function Cards({
  cards,
  children,
}: {
  cards: Assessed[];
  children: (card: Assessed) => ReactNode;
}) {
  const t = useTranslations("intelligence");
  const [isWhole, setWhole] = useState(false);
  return (
    <>
      <ul className="@container divide-y divide-line border-t border-line">
        {cards.slice(0, isWhole ? undefined : FIRST).map((card) => (
          <li key={card.printing.id} className="grid gap-2 px-4 py-3">
            {children(card)}
          </li>
        ))}
      </ul>
      {cards.length > FIRST && (
        <div className="border-t border-line p-3">
          <Button variant="secondary" onClick={() => setWhole(!isWhole)}>
            {isWhole ? t("less") : t("all", { count: cards.length })}
          </Button>
        </div>
      )}
    </>
  );
}

function Row({
  card,
  status,
  closed,
  children,
}: {
  card: Assessed;
  status: Status;
  closed: Closed[];
  children: ReactNode;
}) {
  const t = useTranslations("intelligence");
  const href = evidenceOf(card.printing);
  return (
    <>
      <div className="grid items-center gap-x-6 gap-y-3 @min-[54rem]:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)_auto]">
        <PrintingName printing={card.printing} href={href}>
          <p className="mt-1 flex flex-wrap gap-1">
            <StatusBadge status={status} />
            <Badge>{t(`confidence_${card.confidence}`)}</Badge>
          </p>
        </PrintingName>
        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm @min-[30rem]:grid-cols-4">
          {children}
        </dl>
        <Link
          href={href}
          aria-label={t("evidenceOf", { name: card.printing.name })}
          className="inline-flex min-h-control items-center text-sm text-action hover:underline"
        >
          {t("evidence")}
        </Link>
      </div>
      <Reasons closed={closed} />
    </>
  );
}

/** What it costs, what a careful sale leaves, and what is between them. */
export function DealItem({ card, currency }: { card: Assessed; currency: string }) {
  return (
    <Row card={card} status={card.status} closed={card.closed}>
      <DealFigures card={card} currency={currency} />
    </Row>
  );
}

export function DealFigures({ card, currency }: { card: Assessed; currency: string }) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  const { deal, value } = card;
  if (!deal || !value) return null;
  return (
    <>
      <Figure label={t("offer")} note={t("offerNote")}>
        <bdi>{money(deal.pay, currency)}</bdi>
      </Figure>
      <Figure label={t("cost")} note={t("costNote")}>
        <bdi className="font-semibold">{money(deal.cost, currency)}</bdi>
      </Figure>
      <Figure label={t("resale")} note={t("resaleNote", { count: value.sales })}>
        <bdi>{money(deal.resale, currency, true)}</bdi>
      </Figure>
      <Figure
        label={t("gap")}
        note={t("gapNote", { usual: money(deal.usual_gap, currency, true) ?? "" })}
      >
        <Delta
          amount={Number(deal.gap)}
          fraction={Number(deal.margin)}
          currency={currency}
          isUnsure
          isEstimate
        />
      </Figure>
    </>
  );
}

export function GradingItem({
  card,
  grading,
  currency,
}: {
  card: Assessed;
  grading: GradingRange;
  currency: string;
}) {
  return (
    <Row card={card} status={grading.status} closed={grading.closed}>
      <GradingFigures grading={grading} currency={currency} />
    </Row>
  );
}

export function GradingFigures({ grading, currency }: { grading: GradingRange; currency: string }) {
  const t = useTranslations("intelligence");
  const percent = usePercent();
  return (
    <>
      {(["careful", "usual", "hopeful"] as const).map((name) => (
        <Figure
          key={name}
          label={t(`case_${name}`)}
          note={t("chance", { chance: percent(grading[name].chance) })}
        >
          <Delta amount={Number(grading[name].average)} currency={currency} isUnsure isEstimate />
        </Figure>
      ))}
      <Figure label={t("needed")} note={t("neededNote", { limit: percent(grading.limit) })}>
        {grading.needed === null ? t("never") : <bdi>{percent(grading.needed)}</bdi>}
      </Figure>
    </>
  );
}

export function useDay() {
  const format = useFormatter();
  return (day: string) => format.dateTime(new Date(day), { dateStyle: "medium", timeZone: "UTC" });
}
