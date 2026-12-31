"use client";

import { useNow, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Delta } from "@/components/ui/delta";
import { Panel } from "@/components/ui/panel";
import { Stat, StatStrip } from "@/components/ui/stat";
import { useLanguageName, useMoney } from "@/features/cards/describe";
import { useDay } from "./assessed";
import { evidenceOf, PrintingName, usePercent } from "./printing";
import type { Found } from "./queries";
import { daysLate, largest } from "./standing";

export function useMarketName() {
  const t = useTranslations("intelligence");
  const language = useLanguageName();
  return (one: { game: string; language: string }) =>
    `${t(one.game === "pokemon" ? "pokemon" : "onePiece")}, ${language(one.language as "en")}`;
}

function Change({ value, children }: { value: string | null; children: ReactNode }) {
  if (value === null) return null;
  return (
    <span className="inline-flex items-center gap-1">
      <Delta fraction={Number(value)} digits={1} /> {children}
    </span>
  );
}

/** The middle card of each market, and why most cards are not looked at. */
export function Markets({ markets }: { markets: Found["markets"] }) {
  const health = useTranslations("health");
  const t = useTranslations("intelligence");
  const name = useMarketName();
  const percent = usePercent();
  const day = useDay();
  const now = useNow();
  return (
    <section aria-label={t("overview")}>
      <StatStrip className="lg:grid-cols-3">
        {markets.map((market) => {
          const late = daysLate(market.priced_on, now.getTime());
          return (
            <Stat
              key={market.game + market.language}
              label={name(market)}
              value={
                market.pulse.cards > 0 ? (
                  <span className="flex flex-wrap gap-x-4 text-base">
                    <Change value={market.pulse.week}>{t("inWeek")}</Change>
                    <Change value={market.pulse.month}>{t("inMonth")}</Change>
                  </span>
                ) : (
                  <span className="text-base">{t("notKnown")}</span>
                )
              }
              note={
                <span className="grid gap-1">
                  {market.pulse.rising !== null && (
                    <span>
                      {t("rising", {
                        share: percent(market.pulse.rising),
                        count: market.pulse.cards,
                      })}
                    </span>
                  )}
                  {market.priced_on && (
                    <span className={late === null ? undefined : "font-medium text-warn"}>
                      {t("pricedOn", { date: day(market.priced_on) })}
                      {late !== null && ` ${t("late", { days: late })}`}
                    </span>
                  )}
                  {market.is_unusual && (
                    <span className="font-medium text-danger">{health("unusualNote")}</span>
                  )}
                  <details>
                    <summary className="cursor-pointer">
                      {t("ranked", { count: market.ranked, all: market.considered })}
                    </summary>
                    <ul className="mt-1 grid list-disc gap-0.5 ps-5">
                      {largest(market.left_out).map(([reason, count]) => (
                        <li key={reason}>
                          {count}: {t(`left_${reason as "price"}`)}
                        </li>
                      ))}
                    </ul>
                  </details>
                </span>
              }
            />
          );
        })}
      </StatStrip>
    </section>
  );
}

/** What moved, in four states. It is no list to buy from. */
export function Movers({ found: { movers, currency } }: { found: Found }) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      {movers.map(({ state, cards }) => (
        <Panel
          key={state}
          title={t(`state_${state as "hype"}`)}
          note={t(`state_${state as "hype"}_note`)}
          flush
        >
          {cards.length === 0 ? (
            <p className="px-4 pb-4 text-sm text-muted">{t("noMovers")}</p>
          ) : (
            <ul className="divide-y divide-line border-t border-line">
              {cards.map(({ printing, price, month }) => (
                <li
                  key={printing.id}
                  className="flex items-center justify-between gap-3 px-4 py-2.5"
                >
                  <PrintingName printing={printing} href={evidenceOf(printing)} />
                  <p className="shrink-0 text-end text-sm">
                    <bdi className="block">{money(price, currency)}</bdi>
                    {month !== null && <Delta fraction={Number(month)} />}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      ))}
    </div>
  );
}

export function Characters({ characters }: { characters: Found["characters"] }) {
  const t = useTranslations("intelligence");
  const market = useMarketName();
  const percent = usePercent();
  return (
    <Panel title={t("characters")} note={t("charactersNote")} flush>
      {characters.length === 0 ? (
        <p className="px-4 pb-4 text-sm text-muted">{t("noMovers")}</p>
      ) : (
        <ol className="divide-y divide-line border-t border-line text-sm">
          {characters.map((one) => (
            <li
              key={one.game + one.language + one.name}
              className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 px-4 py-2.5"
            >
              <p className="min-w-0">
                <bdi className="font-medium wrap-anywhere">{one.name}</bdi>{" "}
                <span className="text-xs text-muted">
                  {market(one)} · {t("charactersOf", { count: one.pulse.cards })}
                  {one.sales && ` · ${t("charactersSales", { count: one.sales.quarter })}`}
                </span>
              </p>
              <p className="flex flex-wrap items-baseline gap-x-3">
                <Change value={one.pulse.month}>{t("inMonth")}</Change>
                {one.pulse.rising !== null && (
                  <span className="text-xs text-muted">
                    {t("roseShare", { share: percent(one.pulse.rising) })}
                  </span>
                )}
              </p>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  );
}
