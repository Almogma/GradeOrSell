"use client";

import { ChevronDown, ExternalLink } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useId, useState, type ReactNode } from "react";
import { lines } from "@/components/chart/points";
import { TimeChart } from "@/components/chart/time-chart";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Delta } from "@/components/ui/delta";
import { Meter } from "@/components/ui/meter";
import { useLanguageName, useMoney } from "@/features/cards/describe";
import { Offers } from "@/features/buying/offers";
import { offerSearchUrl, soldSearchUrl } from "@/features/cards/ebay";
import { ZoomPicture } from "@/features/cards/zoom";
import { WatchButton } from "@/features/watchlist/watch-button";
import { cn } from "@/lib/cn";
import type { Graded, Opportunity, Printing } from "./queries";
import { parts, rawOrGraded, reasonsAgainst, reasonsFor } from "./reasons";

export function usePercent() {
  const format = useFormatter();
  return (fraction: string | number, sign = false) =>
    format.number(Number(fraction), {
      style: "percent",
      maximumFractionDigits: 0,
      ...(sign && { signDisplay: "exceptZero" }),
    });
}

/** The picture and the name, for every list of the page. */
export function PrintingName({ printing, children }: { printing: Printing; children?: ReactNode }) {
  const language = useLanguageName();
  const { name, number, version, set_name, finish } = printing;
  const details = [
    version,
    set_name,
    language(printing.language),
    finish !== "Normal" && finish,
  ].filter(Boolean);
  return (
    <div className="flex min-w-0 items-center gap-3">
      <ZoomPicture
        size="medium"
        item={{
          card: { ...printing, kind: "card", set_code: "" },
          photo_id: null,
          picture: printing.picture_url
            ? {
                small_url: printing.picture_url,
                large_url: printing.large_picture_url,
                likeness: "same",
                similar_url: "",
              }
            : null,
        }}
      />
      <div className="min-w-0">
        <p className="font-medium wrap-anywhere">
          <bdi>{name}</bdi>{" "}
          <bdi className="inline-block max-w-full text-sm font-normal text-muted">{number}</bdi>
        </p>
        <p className="text-xs text-muted">
          {details.map((part, index) => (
            <span key={index}>
              {index > 0 && " · "}
              <bdi>{part}</bdi>
            </span>
          ))}
        </p>
        {children}
      </div>
    </div>
  );
}

/** A card of the ranking: what it costs, what cards like it did, and behind a button why. */
export function OpportunityItem({
  card,
  currency,
  weeks,
  rankedOn,
  hasOffers,
}: {
  card: Opportunity;
  currency: string;
  weeks: string;
  rankedOn: string;
  hasOffers: boolean;
}) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  const percent = usePercent();
  const id = useId();
  const [isOpen, setOpen] = useState(false);
  const { printing, graded } = card;
  const against = reasonsAgainst(card);
  return (
    <li className="px-4 py-3">
      <div className="grid items-center gap-x-6 gap-y-3 @min-[54rem]:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)_auto]">
        <PrintingName printing={printing}>
          <p className="mt-1 flex flex-wrap gap-1">
            {card.owned > 0 && <Badge>{t("owned", { count: card.owned })}</Badge>}
            {against.length > 0 && (
              <Badge tone="warn">{t("cautions", { count: against.length })}</Badge>
            )}
            {rawOrGraded(card) === "grade" && <Badge tone="good">{t("gradePays")}</Badge>}
          </p>
        </PrintingName>
        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm @min-[30rem]:grid-cols-4">
          <Figure
            label={t("score")}
            note={<Meter share={Number(card.score) / 100} className="mt-1 max-w-20" />}
          >
            <span className="font-semibold tabular-nums">{Math.floor(Number(card.score))}</span>
          </Figure>
          <Figure
            label="RAW"
            note={
              card.month_change !== null && (
                <span className="inline-flex flex-wrap items-center gap-x-1">
                  <Delta fraction={Number(card.month_change)} />
                  {t("inMonth")}
                </span>
              )
            }
          >
            <bdi>{money(card.price, currency)}</bdi>
          </Figure>
          <Figure label={t("cost")} note={t("costNote")}>
            <bdi>{money(card.cost, currency)}</bdi>
          </Figure>
          <Figure
            label={t("likeIt", { period: t(`weeks_${weeks as "52"}`) })}
            note={t("tenths", {
              low: money(card.net.low, currency) ?? "",
              high: money(card.net.high, currency) ?? "",
            })}
          >
            <Delta amount={Number(card.net.middle)} currency={currency} isUnsure />
          </Figure>
        </dl>
        <Button
          variant="secondary"
          aria-expanded={isOpen}
          aria-controls={id}
          aria-label={t(isOpen ? "hideOf" : "whyOf", { name: printing.name })}
          onClick={() => setOpen(!isOpen)}
          className="justify-self-start"
        >
          {t(isOpen ? "hide" : "why")}
          <ChevronDown size={14} aria-hidden="true" className={cn(isOpen && "rotate-180")} />
        </Button>
      </div>
      {isOpen && (
        <div
          id={id}
          className="mt-4 grid items-start gap-x-8 gap-y-5 border-t border-line pt-4 text-sm @min-[54rem]:grid-cols-2"
        >
          <Why card={card} currency={currency} />
          <Block title={t("against")}>
            <ul className="grid list-disc gap-1 ps-5">
              {against.map((reason) => (
                <li key={reason}>
                  {t(`against_${reason}`, {
                    change: percent(card.month_change ?? 0, true),
                    average: money(graded?.average, currency) ?? "",
                    parts: card.unknown.map((part) => t(`part_${part}`)).join(", "),
                  })}
                </li>
              ))}
              <li>
                {t("against_tenth", {
                  low: percent(card.change.low, true),
                  period: t(`weeks_${weeks as "52"}`),
                })}
              </li>
              <li>{t("against_liquidity")}</li>
            </ul>
          </Block>
          <Block title={t("score")}>
            <ul className="grid gap-2">
              {parts.map((part) => (
                <li key={part} className="grid grid-cols-[1fr_5rem_2.5rem] items-center gap-3">
                  <span>{t(`part_${part}`)}</span>
                  <Meter share={(card.parts[part] ?? 0) / 100} />
                  <span className="text-end text-muted tabular-nums">
                    {card.unknown.includes(part) ? "?" : Math.round(card.parts[part] ?? 0)}
                  </span>
                </li>
              ))}
            </ul>
          </Block>
          <Block title={t("rawOrGraded")}>
            <p>
              {t(`graded_${rawOrGraded(card)}`, {
                average: money(graded?.average, currency) ?? "",
                chance: percent(graded?.chance ?? 0),
              })}
            </p>
            {graded && (
              <dl className="mt-2 grid grid-cols-3 gap-3">
                <Figure label="PSA 10" note={t("sales", { count: graded.sales })}>
                  <Delta amount={Number(graded.if_ten)} currency={currency} isUnsure />
                </Figure>
                <Figure label="PSA 9">
                  {graded.if_nine ? (
                    <Delta amount={Number(graded.if_nine)} currency={currency} isUnsure />
                  ) : (
                    t("notKnown")
                  )}
                </Figure>
                <Figure label={t("lower")}>
                  {graded.if_lower ? (
                    <Delta amount={Number(graded.if_lower)} currency={currency} isUnsure />
                  ) : (
                    t("notKnown")
                  )}
                </Figure>
              </dl>
            )}
            {graded && <ReadyTen {...{ card, graded, currency, hasOffers }} />}
          </Block>
          <Block title={t("wanted")}>
            <Wanted card={card} />
          </Block>
          <Block title={t("history")}>
            <PriceLine card={card} currency={currency} rankedOn={rankedOn} />
          </Block>
          <Block title={t("invalid")}>
            <ul className="grid list-disc gap-1 ps-5">
              {(["offers", "character", "reprint", "copy"] as const).map((event) => (
                <li key={event}>{t(`invalid_${event}`)}</li>
              ))}
            </ul>
            <p className="mt-3 flex flex-wrap gap-x-4">
              <Out href={printing.url}>TCGplayer</Out>
              <Out href={soldSearchUrl({ ...printing, kind: "card" }, null)}>{t("soldSearch")}</Out>
              {graded?.url && <Out href={graded.url}>{t("gradedSales")}</Out>}
            </p>
            <div className="mt-2">
              <WatchButton
                card={printing}
                prices={{
                  raw: { amount: card.price, sales: null, is_sure: true },
                  "10":
                    graded && graded.sales > 0
                      ? {
                          amount: graded.ten,
                          sales: graded.sales,
                          is_sure: graded.caution !== "unsure",
                        }
                      : null,
                }}
                currency={currency}
              />
            </div>
          </Block>
        </div>
      )}
    </li>
  );
}

function Why({ card, currency }: { card: Opportunity; currency: string }) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  const percent = usePercent();
  const found = reasonsFor(card);
  return (
    <Block title={t("whyTitle")}>
      <ul className="grid list-disc gap-1 ps-5">
        <li>{t("for_score", { score: Math.floor(Number(card.score)) })}</li>
        {found.map((part) => (
          <li key={part}>
            {t(`for_${part}`, {
              offer: money(card.lowest_offer, currency) ?? "",
              price: money(card.price, currency) ?? "",
              count: card.others,
              change: percent(card.character_change ?? 0, true),
              comparable: money(card.comparable, currency) ?? "",
            })}
          </li>
        ))}
      </ul>
    </Block>
  );
}

const TEN = { company: "PSA", grade: "10" };

/** Whether to buy the 10 itself, and what eBay has of it. */
function ReadyTen({
  card: { printing },
  graded,
  currency,
  hasOffers,
}: {
  card: Opportunity;
  graded: Graded;
  currency: string;
  hasOffers: boolean;
}) {
  const t = useTranslations("intelligence");
  const money = useMoney();
  const [isOpen, setOpen] = useState(false);
  const most = Number(graded.most_ready_dollars);
  const card = { ...printing, kind: "card" as const };
  return (
    <div className="mt-3 grid gap-1">
      {graded.own_ten !== null && Number(graded.own_ten) > 0 && (
        <p>{t("ownTen", { own: money(graded.own_ten, currency) ?? "" })}</p>
      )}
      {most > 0 && <p>{t("readyTen", { most: money(graded.most_ready, currency) ?? "" })}</p>}
      {hasOffers && (
        <Button
          variant="secondary"
          aria-expanded={isOpen}
          className="mt-1 justify-self-start"
          onClick={() => setOpen(!isOpen)}
        >
          {t(isOpen ? "hideTens" : "readyTens")}
        </Button>
      )}
      {isOpen && (
        <Offers
          id={printing.id}
          grade="10"
          most={most}
          allUrl={offerSearchUrl(card, Number(graded.ten_dollars), TEN)}
          soldUrl={soldSearchUrl(card, TEN)}
        />
      )}
    </div>
  );
}

/** How often graded copies of the card, and of its character, are sold. */
function Wanted({ card: { sales, following } }: { card: Opportunity }) {
  const t = useTranslations("intelligence");
  const percent = usePercent();
  return (
    <div className="grid gap-1">
      <p>{sales ? t(`wanted_${sales.pace}`, { count: sales.quarter }) : t("wantedUnknown")}</p>
      {sales?.recent != null && sales.before != null && (
        <p>{t("wantedMonths", { recent: sales.recent, before: sales.before })}</p>
      )}
      {following && (
        <p>
          {t("wantedCharacter", {
            name: following.name,
            count: following.sales.quarter,
            cards: following.cards,
          })}{" "}
          {following.change !== null &&
            t("wantedCharacterChange", { change: percent(following.change, true) })}
        </p>
      )}
      {(sales || following) && <p className="text-xs text-muted">{t("wantedNote")}</p>}
    </div>
  );
}

function PriceLine({
  card,
  currency,
  rankedOn,
}: {
  card: Opportunity;
  currency: string;
  rankedOn: string;
}) {
  const t = useTranslations("intelligence");
  const format = useFormatter();
  const end = Date.parse(rankedOn) + 24 * 60 * 60 * 1000;
  const history = card.history.map(({ at, value }) => ({
    observed_at: at,
    amount: value,
    currency,
  }));
  if (history.length < 2) return <p className="text-muted">{t("noHistory")}</p>;
  const points = lines(history, end);
  const text = (amount: number) => format.number(amount, { style: "currency", currency });
  return (
    <TimeChart
      series={[{ name: "RAW", tone: "raw", look: "steps", parts: points }]}
      start={points[0]?.[0]?.at ?? end}
      end={end}
      label={t("historyOf", { name: card.printing.name })}
      text={text}
      axisText={(amount) =>
        format.number(amount, { style: "currency", currency, maximumFractionDigits: 0 })
      }
      className="h-44"
    />
  );
}

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="min-w-0">
      <h3 className="mb-1.5 font-semibold">{title}</h3>
      {children}
    </section>
  );
}

export function Figure({
  label,
  note,
  children,
}: {
  label: string;
  note?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="min-w-0">
      <dt className="caption">{label}</dt>
      <dd>{children}</dd>
      {note && <dd className="text-xs text-muted">{note}</dd>}
    </div>
  );
}

export function Out({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="inline-flex min-h-control items-center gap-1 text-action hover:underline lg:min-h-7"
    >
      {children}
      <ExternalLink size={12} aria-hidden="true" />
    </a>
  );
}
