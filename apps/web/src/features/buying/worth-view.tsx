"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink, SearchX } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState, type ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Delta } from "@/components/ui/delta";
import { Empty } from "@/components/ui/empty";
import { FilterBar } from "@/components/ui/filter-bar";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Pager } from "@/components/ui/pager";
import { Panel } from "@/components/ui/panel";
import { Segmented } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import { UsualCostsButton } from "@/features/advice/usual-costs-button";
import { useLanguageName, useMoney } from "@/features/cards/describe";
import { offerSearchUrl, soldSearchUrl } from "@/features/cards/ebay";
import { ZoomPicture } from "@/features/cards/zoom";
import { gameList } from "@/features/cards/queries";
import { GameColor, useGame } from "@/features/games/game";
import { WatchButton } from "@/features/watchlist/watch-button";
import { currentChoices, replaceAddress } from "@/lib/address";
import { priceSources } from "@/lib/price-sources";
import { cn } from "@/lib/cn";
import type { components } from "@/lib/api/schema";
import {
  budgets,
  kinds,
  noFilters,
  PAGE_SIZE,
  parseFilters,
  scale,
  shares,
  sortOf,
  sorts,
  toAddress,
  type BuyFilters,
} from "./filters";
import { GainScale } from "./gain-scale";
import { Offers } from "./offers";
import { worthBuying } from "./queries";

type BuyRow = components["schemas"]["BuyRow"];
type Found = components["schemas"]["WorthBuying"];

const steps = ["centering", "corners", "surface", "photos"] as const;

/** Raw cards that bring a chosen gain when they get a PSA 10, with what speaks against each. */
export function WorthBuyingView() {
  const t = useTranslations("worthBuying");
  const cards = useTranslations("cards");
  const money = useMoney();
  const percent = usePercent();
  const games = useQuery(gameList);
  const filters = parseFilters(useSearchParams());
  const found = useQuery(worthBuying(filters));
  const show = (change: Partial<BuyFilters>) =>
    replaceAddress(toAddress({ ...parseFilters(currentChoices()), page: 1, ...change }), {
      toTop: "page" in change,
    });
  const currency = found.data?.currency ?? "USD";
  const rows = found.data?.items ?? [];
  const lookedThrough = (games.data ?? []).filter(({ slug }) => found.data?.games.includes(slug));
  const spread = found.data?.spread;
  const spreadOf = (slug: string) => spread && (slug ? spread[slug] : sumUp(Object.values(spread)));
  const gameTab = (slug: string, name: string) => ({
    value: slug,
    label: (
      <>
        {name}
        <span className="font-normal tabular-nums">{fitting(spreadOf(slug), filters.gain)}</span>
      </>
    ),
  });
  const sort = sortOf(filters);
  const active = (["kind", "budget", "share"] as const).filter(
    (name) => filters[name] !== noFilters[name],
  );

  return (
    <>
      <PageHeader
        title={t("title")}
        intro={t("intro", { years: found.data?.years ?? 6 })}
        actions={<UsualCostsButton />}
      />
      <GainScale
        value={filters.gain}
        spread={spreadOf(filters.game)}
        onChange={(gain) => show({ gain })}
      />
      <Segmented
        label={cards("game")}
        value={filters.game}
        options={[
          gameTab("", t("bothGames")),
          ...lookedThrough.map(({ slug, name }) => gameTab(slug, shortName(name))),
        ]}
        onChange={(game) => show({ game })}
        className="mb-3 flex sm:inline-flex *:flex-auto"
      />
      <FilterBar
        q={filters.q}
        placeholder={t("search")}
        onSearch={(q) => show({ q })}
        active={active.length}
        onClear={() =>
          show({
            ...noFilters,
            gain: filters.gain,
            game: filters.game,
            sort: filters.sort,
          })
        }
      >
        <Select
          label={t("show")}
          value={filters.kind}
          isActive={filters.kind !== ""}
          onChange={(event) => show({ kind: event.target.value as BuyFilters["kind"] })}
        >
          <option value="">{t("kind_all")}</option>
          {kinds.map((kind) => (
            <option key={kind} value={kind}>
              {t(`kind_${kind}`)}
            </option>
          ))}
        </Select>
        <Select
          label={t("budget")}
          value={filters.budget}
          isActive={filters.budget !== ""}
          onChange={(event) => show({ budget: event.target.value as BuyFilters["budget"] })}
        >
          <option value="">{t("anyPrice")}</option>
          {budgets.map((amount) => (
            <option key={amount} value={amount}>
              {t("upTo", { amount: money(amount, currency) ?? amount })}
            </option>
          ))}
        </Select>
        <Select
          label={t("share")}
          value={filters.share}
          isActive={filters.share !== noFilters.share}
          onChange={(event) => show({ share: event.target.value as BuyFilters["share"] })}
        >
          <option value="">
            {found.data
              ? t(isOwn(found.data.own) ? "shareOwn" : "shareAssumed", {
                  share: percent(found.data.own.share),
                })
              : t("shareUsual")}
          </option>
          {shares.map((share) => (
            <option key={share} value={share}>
              {t("shareOf", { share: percent(share) })}
            </option>
          ))}
        </Select>
        <Select
          label={cards("sort")}
          value={sort}
          className="lg:ms-auto"
          onChange={(event) => show({ sort: event.target.value as BuyFilters["sort"] })}
        >
          {sorts.map((sort) => (
            <option key={sort} value={sort}>
              {t(`sort_${sort}`)}
            </option>
          ))}
        </Select>
      </FilterBar>
      {found.isPending && <Skeleton className="h-96" />}
      {found.isError && <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />}
      {found.data && (
        <>
          <p className="mb-3 text-sm text-muted" role="status">
            {cards("cardCount", { count: found.data.total })}
            {found.data.is_on && (
              <>
                {" · "}
                {t("progress", {
                  sets: found.data.progress.sets,
                  checked: found.data.progress.checked,
                  waiting: found.data.progress.sets_waiting,
                })}
              </>
            )}
            {rows.length > 1 && sort === "near" && (
              <>
                {" · "}
                {t("ordered", { gain: percent(String(filters.gain / 100)) })}
              </>
            )}
          </p>
          {rows.length === 0 ? (
            <Empty
              icon={SearchX}
              title={!found.data.is_on ? t("off") : t(found.data.progress.sets ? "empty" : "soon")}
            >
              {found.data.unsure > 0 && (
                <Button variant="secondary" onClick={() => show({ kind: "unsure" })}>
                  {t("unsureToo", { count: found.data.unsure })}
                </Button>
              )}
              {(active.length > 0 || filters.q || filters.game) && (
                <Button variant="secondary" onClick={() => show(noFilters)}>
                  {t("clear")}
                </Button>
              )}
            </Empty>
          ) : (
            <ul
              aria-busy={found.isPlaceholderData}
              className={cn(
                "@container divide-y divide-line overflow-hidden panel transition-opacity",
                found.isPlaceholderData && "opacity-50",
              )}
            >
              {rows.map((row) => (
                <Row key={row.id} row={row} currency={currency} hasOffers={found.data.has_offers} />
              ))}
            </ul>
          )}
          <Pager
            page={filters.page}
            pages={Math.ceil(found.data.total / PAGE_SIZE)}
            onChange={(page) => show({ page })}
          />
          <Method found={found.data} />
        </>
      )}
    </>
  );
}

/** "One Piece" is enough on a button and on a card. */
const shortName = (name: string) => name.replace(/ Card Game$/, "");

const sumUp = (spreads: number[][]) =>
  spreads.reduce<number[]>((sum, counts) => counts.map((count, at) => count + (sum[at] ?? 0)), []);

const fitting = (counts: number[] | undefined, gain: number) =>
  counts?.slice(Math.ceil((gain - scale.min) / scale.step)).reduce((sum, count) => sum + count, 0);

const isOwn = (own: Found["own"]) => own.results >= own.needed;

function usePercent() {
  const format = useFormatter();
  return (fraction: string) =>
    format.number(Number(fraction), { style: "percent", maximumFractionDigits: 0 });
}

function Row({ row, currency, hasOffers }: { row: BuyRow; currency: string; hasOffers: boolean }) {
  const [isOpen, setOpen] = useState(false);
  const t = useTranslations("worthBuying");
  const language = useLanguageName();
  const money = useMoney();
  const percent = usePercent();
  const { caution, average, second } = row;
  const secondSource = second && priceSources[second.source];
  const game = useGame(row.game);
  // A gain that something speaks against does not get the colour of one.
  const isUnsure = caution !== null;
  // The calculation then counts a 9 as the raw price at most.
  const isNineDoubtful =
    row.nine !== null && (!row.nine.is_sure || Number(row.nine.value) > Number(row.ten.value));
  const card = { ...row, kind: "card", set_code: "" } as const;
  return (
    <li className="grid items-center gap-x-6 gap-y-3 px-4 py-3 @min-[54rem]:grid-cols-[minmax(0,1fr)_21rem_15rem] @min-[71rem]:grid-cols-[minmax(0,1fr)_34rem_19rem] @min-[94rem]:grid-cols-[minmax(0,1fr)_52rem_30rem]">
      <div className="flex items-center gap-3">
        <ZoomPicture
          size="medium"
          item={{
            card,
            photo_id: null,
            picture: row.picture_url
              ? {
                  small_url: row.picture_url,
                  large_url: row.large_picture_url,
                  likeness: "same",
                  similar_url: "",
                }
              : null,
          }}
        />
        <div className="min-w-0">
          <GameColor game={game} className="mb-0.5 flex">
            <Badge className="bg-game-soft text-game">{game && shortName(game.name)}</Badge>
          </GameColor>
          <p className="font-medium wrap-anywhere">
            <bdi>{row.name}</bdi>{" "}
            <bdi className="inline-block max-w-full text-sm font-normal text-muted">
              {row.number}
            </bdi>
          </p>
          <p className="text-xs text-muted">
            {[
              row.version,
              row.set_name,
              language(row.language),
              row.finish !== "Normal" && row.finish,
            ]
              .filter(Boolean)
              .map((part, index) => (
                <span key={index}>
                  {index > 0 && " · "}
                  <bdi>{part}</bdi>
                </span>
              ))}
            {row.owned > 0 && <> · {t("owned", { count: row.owned })}</>}
          </p>
        </div>
      </div>
      <dl className="grid grid-cols-3 gap-x-4 gap-y-2 text-sm @min-[40rem]:grid-cols-5 @min-[54rem]:grid-cols-3 @min-[71rem]:grid-cols-5">
        <Figure label="RAW">
          <bdi>{money(row.price, currency)}</bdi>
        </Figure>
        <Figure
          label="PSA 10"
          note={
            <Delta
              amount={Number(row.if_ten)}
              fraction={Number(row.gain)}
              currency={currency}
              isUnsure={isUnsure}
            />
          }
        >
          <bdi>{money(row.ten.value, currency)}</bdi>
        </Figure>
        <Figure
          label="PSA 9"
          note={average && <Delta amount={Number(average.if_nine)} currency={currency} />}
        >
          <bdi className={isNineDoubtful ? "text-muted" : undefined}>
            {row.nine ? money(row.nine.value, currency) : t("notKnown")}
          </bdi>
        </Figure>
        <Figure
          label={t("average")}
          note={
            average && (
              <Delta
                amount={Number(average.profit)}
                fraction={Number(average.rate)}
                currency={currency}
                isUnsure={isUnsure}
              />
            )
          }
        >
          {average ? t("chance", { chance: percent(average.chance) }) : t("notKnown")}
        </Figure>
        <Figure label={t("most")}>
          <bdi>{Number(row.most) > 0 ? money(row.most, currency) : t("noPrice")}</bdi>
        </Figure>
      </dl>
      <div className="min-w-0 text-sm">
        {caution && <Badge tone="warn">{t(caution)}</Badge>}
        <ul className="mt-1 grid gap-0.5 text-xs text-muted">
          {caution === "estimate" && second ? (
            <li>{t(second.is_enough ? "why_sold" : "why_few_sold")}</li>
          ) : (
            caution && <li>{t(`why_${caution}`, { growth: percent(row.growth ?? "0") })}</li>
          )}
          {second && (
            <li>
              {t("second", {
                price: money(second.value, currency) ?? "",
                count: second.sales,
                days: second.days,
              })}{" "}
              {secondSource ? (
                <a
                  href={secondSource.url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-action hover:underline"
                >
                  {secondSource.name}
                </a>
              ) : (
                second.source
              )}
            </li>
          )}
          {average && <li>{t("rate", { rate: percent(average.ten_rate), count: row.graded })}</li>}
          {Number(average?.needed) > 0 && (
            <li>{t("needed", { needed: percent(average?.needed ?? "0") })}</li>
          )}
          {average && row.growth === null && <li>{t("growthUnknown")}</li>}
          {isNineDoubtful && <li>{t("doubtfulNine")}</li>}
          {row.quarter !== null && <li>{t("quarter", { count: row.quarter })}</li>}
        </ul>
        <p className="mt-1 flex flex-wrap gap-x-4">
          {Number(row.most_dollars) >= 1 && (
            <Out href={offerSearchUrl(card, Number(row.most_dollars))}>{t("find")}</Out>
          )}
          <Out href={row.url}>TCGplayer</Out>
          <Out href={row.graded_url || soldSearchUrl(card, { company: "PSA", grade: "10" })}>
            {t("sales")}
          </Out>
        </p>
        <div className="mt-2">
          <WatchButton
            card={row}
            prices={{
              raw: { amount: row.price, sales: null, is_sure: row.is_price_sound },
              "10": row.ten.sales > 0 ? { ...row.ten, amount: row.ten.value } : null,
            }}
            currency={currency}
          />
        </div>
      </div>
      {hasOffers && (
        <div className="col-span-full grid gap-2">
          <Button
            variant="secondary"
            aria-expanded={isOpen}
            className="justify-self-start"
            onClick={() => setOpen(!isOpen)}
          >
            {t(isOpen ? "hideOffers" : "offers")}
          </Button>
          {isOpen && (
            <Offers
              id={row.id}
              most={Number(row.most_dollars)}
              allUrl={offerSearchUrl(card, Number(row.most_dollars))}
              soldUrl={soldSearchUrl(card, null)}
            />
          )}
        </div>
      )}
    </li>
  );
}

function Out({ href, children }: { href: string; children: ReactNode }) {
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

/** What the numbers assume, and what to look at before paying. */
function Method({ found: { plan, own, currency } }: { found: Found }) {
  const t = useTranslations("worthBuying");
  const money = useMoney();
  const percent = usePercent();
  const format = useFormatter();
  return (
    <div className="mt-4 grid items-start gap-4 lg:grid-cols-2">
      <Panel title={t("check")}>
        <ul className="grid list-disc gap-1.5 ps-5 text-sm">
          {steps.map((step) => (
            <li key={step}>{t(`check_${step}`)}</li>
          ))}
        </ul>
      </Panel>
      <Panel title={t("how")}>
        <div className="grid gap-2 text-sm text-muted">
          <p>{t("howGain", { least: percent(plan.least_gain) })}</p>
          <p>{t("howChance", { share: percent(plan.share_of_rate) })}</p>
          <p>
            {isOwn(own)
              ? t(own.is_used ? "ownUsed" : "ownNotUsed", {
                  results: own.results,
                  tens: own.tens,
                  expected: format.number(Number(own.expected), { maximumFractionDigits: 1 }),
                  share: percent(own.share),
                })
              : t("ownTooFew", { results: own.results, needed: own.needed })}{" "}
            {own.without_rate > 0 && t("ownWithoutRate", { count: own.without_rate })}{" "}
            <Link href="/submissions" className="text-action underline">
              {t("ownLink")}
            </Link>
          </p>
          <p>{t("howPrices")}</p>
          <p>
            {t("howCosts", {
              shipping: money(plan.shipping, currency) ?? "",
              tax: percent(plan.tax_rate),
              from: money(plan.tax_from, currency) ?? "",
            })}
          </p>
          <p>{t("notAdvice")}</p>
        </div>
      </Panel>
    </div>
  );
}

function Figure({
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
      {note && (
        <dd className="text-xs text-muted">
          <bdi>{note}</bdi>
        </dd>
      )}
    </div>
  );
}
