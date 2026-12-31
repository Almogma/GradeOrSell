"use client";

import { useQuery } from "@tanstack/react-query";
import { SearchX } from "lucide-react";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button";
import { Empty } from "@/components/ui/empty";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Panel } from "@/components/ui/panel";
import { UsualCostsButton } from "@/features/advice/usual-costs-button";
import { useMoney } from "@/features/cards/describe";
import { currentChoices, replaceAddress } from "@/lib/address";
import { Cards, DealItem, GradingItem, useDay } from "./assessed";
import { BudgetPicker } from "./budget-picker";
import { parseChoices, toAddress, type Choices } from "./choices";
import { Explorer } from "./explorer";
import { Characters, Markets, Movers } from "./heat";
import { usePercent } from "./printing";
import { marketIntelligence, type Found, type Model } from "./queries";
import { ReadyTens } from "./ready-tens";

/** How the market moves, and the few cards about which enough is known. */
export function MarketView() {
  const t = useTranslations("intelligence");
  const choices = parseChoices(useSearchParams());
  const found = useQuery(marketIntelligence(choices));
  const show = (change: Partial<Choices>) =>
    replaceAddress(toAddress({ ...parseChoices(currentChoices()), ...change }), { toTop: false });
  const { data } = found;
  return (
    <>
      <PageHeader title={t("title")} intro={t("intro")} actions={<HeaderActions />} />
      <BudgetPicker choices={choices} currency={data?.currency ?? "USD"} onChange={show} />
      {found.isPending && <Skeleton className="h-96" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {data && data.markets.length === 0 && (
        <Empty icon={SearchX} title={t(data.is_on ? "soon" : "off")}>
          {data.is_on && t("soonNote")}
        </Empty>
      )}
      {data && data.markets.length > 0 && (
        <div className="grid gap-4">
          <Markets markets={data.markets} />
          <Explorer found={data} />
          {!data.is_paused && (
            <>
              <Undervalued found={data} />
              <Grading found={data} />
            </>
          )}
          <ReadyTens ready={data.ready} currency={data.currency} />
          <Movers found={data} />
          <Characters characters={data.characters} />
          <Research found={data} />
        </div>
      )}
    </>
  );
}

function HeaderActions() {
  const t = useTranslations("shadow");
  const health = useTranslations("health");
  return (
    <>
      <ButtonLink href="/market-intelligence/health" variant="secondary">
        {health("open")}
      </ButtonLink>
      <ButtonLink href="/market-intelligence/shadow" variant="secondary">
        {t("open")}
      </ButtonLink>
      <UsualCostsButton />
    </>
  );
}

function Undervalued({ found: { undervalued, currency, has_raw_sales } }: { found: Found }) {
  const t = useTranslations("intelligence");
  return (
    <Panel title={t("undervalued")} note={t("undervaluedNote")} flush>
      {undervalued.length === 0 ? (
        <p className="px-4 pb-4 text-sm text-muted">
          {t(has_raw_sales ? "undervaluedNone" : "undervaluedNoSource")}
        </p>
      ) : (
        <Cards cards={undervalued}>{(card) => <DealItem card={card} currency={currency} />}</Cards>
      )}
    </Panel>
  );
}

function Grading({ found: { grading, currency } }: { found: Found }) {
  const t = useTranslations("intelligence");
  return (
    <Panel title={t("grading")} note={t("gradingNote")} flush>
      {grading.length === 0 ? (
        <p className="px-4 pb-4 text-sm text-muted">{t("gradingNone")}</p>
      ) : (
        <Cards cards={grading}>
          {(card) =>
            card.grading && <GradingItem card={card} grading={card.grading} currency={currency} />
          }
        </Cards>
      )}
    </Panel>
  );
}

/** What each calculation is worth so far, and what became of earlier rankings. */
function Research({ found }: { found: Found }) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  const percent = usePercent();
  const day = useDay();
  const { records, currency, models, cheapest } = found;
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Panel title={t("how")} note={t("howNote")}>
        <Models models={models} />
        <div className="mt-3 grid gap-2 text-sm text-pretty text-muted">
          <p>{t("howGates")}</p>
          <p>{t("howValue")}</p>
          <p>{t("howFactors")}</p>
          <p>{t("howLimits", { from: money(cheapest, currency) ?? "" })}</p>
          <p>{t("notAdvice")}</p>
        </div>
      </Panel>
      <Panel title={t("record")} note={t("recordNote")}>
        {records.length === 0 ? (
          <p className="text-sm text-muted">{t("recordNone")}</p>
        ) : (
          <table className="w-full text-sm tabular-nums">
            <thead>
              <tr className="text-xs text-muted">
                {(["since", "method", "high", "all"] as const).map((column) => (
                  <th key={column} scope="col" className="py-1.5 pe-2 text-start font-medium">
                    {t(`record_${column}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {records.map((record) => (
                <tr key={record.ranked_on} className="border-t border-line">
                  <th scope="row" className="py-1.5 pe-2 text-start font-medium">
                    {day(record.ranked_on)}
                  </th>
                  <td className="py-1.5 pe-2">{record.method}</td>
                  <td className="py-1.5 pe-2">
                    <bdi>{percent(record.high, true)}</bdi>
                  </td>
                  <td className="py-1.5">
                    <bdi>{percent(record.all, true)}</bdi>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </div>
  );
}

const states = { validated: "good", experimental: "accent", rejected: "danger" } as const;

export function Models({ models }: { models: Model[] }) {
  const t = useTranslations("intelligence");
  return (
    <ul className="grid gap-1.5 text-sm">
      {models.map(({ engine, version, kind, state }) => (
        <li key={engine} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
          <span>
            {t(`engine_${engine}`)}{" "}
            <span className="text-xs text-muted">
              {t("version", { version })} · {t(`kind_${kind}`)}
            </span>
          </span>
          <Badge tone={states[state]}>{t(`model_${state}`)}</Badge>
        </li>
      ))}
    </ul>
  );
}
