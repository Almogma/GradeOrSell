"use client";

import { CirclePause, PiggyBank } from "lucide-react";
import { useTranslations } from "next-intl";
import { Empty } from "@/components/ui/empty";
import { Panel } from "@/components/ui/panel";
import { Stat, StatStrip } from "@/components/ui/stat";
import { useMoney } from "@/features/cards/describe";
import { Cards, DealItem, GradingItem } from "./assessed";
import type { Assessed, Found } from "./queries";
import { largest } from "./standing";

/** What passed every check and fits the budget. Mostly nothing, and then it says why. */
export function Explorer({ found }: { found: Found }) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  const { explorer, currency, is_paused, mode } = found;
  if (is_paused)
    return (
      <Panel title={t("explorer")}>
        <Empty icon={CirclePause} title={t("paused")}>
          <p>{t("pausedWhy")}</p>
        </Empty>
      </Panel>
    );
  const { cards, cost, left, considered, closed, reasons, refused } = explorer;
  return (
    <Panel title={t("explorer")} note={t("explorerNote")} flush>
      <div className="grid gap-4 px-4 pb-4">
        {cards.length === 0 ? (
          <Empty icon={PiggyBank} title={t("keep")}>
            <p>{t(mode === "validated" ? "keepValidated" : "keepWhy", { count: considered })}</p>
          </Empty>
        ) : (
          <>
            <StatStrip className="sm:grid-cols-3">
              <Stat label={t("cards")} value={cards.length} note={t("cardsNote")} />
              <Stat
                label={t("spent")}
                value={<bdi>{money(cost, currency)}</bdi>}
                note={t("spentNote")}
              />
              <Stat
                label={t("left")}
                value={<bdi>{money(left, currency)}</bdi>}
                note={t("leftNote")}
              />
            </StatStrip>
            <p className="text-xs text-pretty text-muted">{t("explorerWarning")}</p>
          </>
        )}
        <div className="grid gap-x-8 gap-y-3 text-sm sm:grid-cols-2">
          <Counts
            title={t("stopped", { count: considered })}
            rows={largest(closed).map(([gate, count]) => [t(`gate_${gate as "price"}`), count])}
          />
          <Counts
            title={t("firstReason")}
            rows={largest(reasons).map(([reason, count]) => [
              t(`reason_${reason as "no_sales"}`),
              count,
            ])}
          />
          <Counts
            title={t("refused")}
            rows={largest(refused).map(([limit, count]) => [t(`limit_${limit as "set"}`), count])}
          />
        </div>
      </div>
      {cards.length > 0 && (
        <Cards cards={cards}>{(card) => <Fitting card={card} currency={currency} />}</Cards>
      )}
    </Panel>
  );
}

function Fitting({ card, currency }: { card: Assessed; currency: string }) {
  const isResale = card.closed.length === 0 && Number(card.deal?.gap ?? 0) > 0;
  return isResale || !card.grading ? (
    <DealItem card={card} currency={currency} />
  ) : (
    <GradingItem card={card} grading={card.grading} currency={currency} />
  );
}

function Counts({ title, rows }: { title: string; rows: [string, number][] }) {
  if (rows.length === 0) return null;
  return (
    <section>
      <h3 className="mb-1 font-medium">{title}</h3>
      <ul className="grid gap-0.5">
        {rows.map(([name, count]) => (
          <li key={name} className="flex justify-between gap-4">
            <span className="text-muted">{name}</span>
            <span className="tabular-nums">{count}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
