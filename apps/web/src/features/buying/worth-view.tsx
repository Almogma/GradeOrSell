"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink, SearchX } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import type { ReactNode } from "react";
import { Badge, type Tone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Delta } from "@/components/ui/delta";
import { Empty } from "@/components/ui/empty";
import { FilterBar } from "@/components/ui/filter-bar";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { Pager } from "@/components/ui/pager";
import { Panel } from "@/components/ui/panel";
import { Select } from "@/components/ui/select";
import { UsualCostsButton } from "@/features/advice/usual-costs-button";
import { useLanguageName, useMoney } from "@/features/cards/describe";
import { offerSearchUrl, soldSearchUrl } from "@/features/cards/ebay";
import { CardPicture } from "@/features/cards/picture";
import { gameList } from "@/features/cards/queries";
import { currentChoices, replaceAddress } from "@/lib/address";
import type { components } from "@/lib/api/schema";
import {
  budgets,
  noFilters,
  PAGE_SIZE,
  parseFilters,
  returns,
  shares,
  sorts,
  toAddress,
  verdicts,
  type BuyFilters,
} from "./filters";
import { worthBuying } from "./queries";

type BuyRow = components["schemas"]["BuyRow"];
type Found = components["schemas"]["WorthBuying"];

const tones: Record<BuyRow["verdict"], Tone> = {
  buy: "good",
  bid: "accent",
  too_new: "warn",
  flood: "warn",
  unsure: "warn",
  no: "neutral",
};
const steps = ["centering", "corners", "surface", "photos"] as const;

/** Raw cards to buy and have graded, with the most to pay for each. */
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
  const counts: Partial<Record<BuyRow["verdict"], number>> = found.data?.counts ?? {};
  const currency = found.data?.currency ?? "USD";
  const rows = found.data?.items ?? [];
  const active = (["game", "verdict", "budget", "share", "least"] as const).filter(
    (name) => filters[name] !== noFilters[name],
  );

  // Under “buy or bid” an empty list hides why: each reason leads to its cards.
  const heldBack = filters.verdict
    ? []
    : verdicts.filter((name) => name !== "buy" && name !== "bid" && counts[name]);

  return (
    <>
      <PageHeader title={t("title")} intro={t("intro")} actions={<UsualCostsButton />} />
      <FilterBar
        q={filters.q}
        placeholder={t("search")}
        onSearch={(q) => show({ q })}
        active={active.length}
        onClear={() => show({ ...noFilters, sort: filters.sort })}
      >
        <Select
          label={t("show")}
          value={filters.verdict}
          isActive={filters.verdict !== ""}
          onChange={(event) => show({ verdict: event.target.value as BuyFilters["verdict"] })}
        >
          <option value="">{t("both")}</option>
          {verdicts.map((verdict) => (
            <option key={verdict} value={verdict}>
              {t("option", { name: t(verdict), count: counts[verdict] ?? 0 })}
            </option>
          ))}
        </Select>
        <Select
          label={cards("game")}
          value={filters.game}
          isActive={filters.game !== ""}
          onChange={(event) => show({ game: event.target.value })}
        >
          <option value="">{cards("allGames")}</option>
          {games.data?.map(({ slug, name }) => (
            <option key={slug} value={slug}>
              {name}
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
          {shares.map((share) => (
            <option key={share} value={share}>
              {t("shareOf", { share: percent(share) })}
            </option>
          ))}
        </Select>
        <Select
          label={t("least")}
          value={filters.least}
          isActive={filters.least !== noFilters.least}
          onChange={(event) => show({ least: event.target.value as BuyFilters["least"] })}
        >
          {returns.map((least) => (
            <option key={least} value={least}>
              {t("leastOf", { share: percent(least) })}
            </option>
          ))}
        </Select>
        <Select
          label={cards("sort")}
          value={filters.sort}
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
          </p>
          {rows.length === 0 ? (
            <Empty
              icon={SearchX}
              title={
                !found.data.is_on ? t("off") : t(found.data.progress.checked ? "empty" : "soon")
              }
            >
              {found.data.is_on && heldBack.length > 0 && <p className="w-full">{t("heldBack")}</p>}
              {found.data.is_on &&
                heldBack.map((verdict) => (
                  <Button key={verdict} variant="secondary" onClick={() => show({ verdict })}>
                    {t("option", { name: t(verdict), count: counts[verdict] ?? 0 })}
                  </Button>
                ))}
              {(active.length > 0 || filters.q) && (
                <Button variant="secondary" onClick={() => show(noFilters)}>
                  {t("clear")}
                </Button>
              )}
            </Empty>
          ) : (
            <ul className="divide-y divide-line overflow-hidden panel">
              {rows.map((row) => (
                <Row key={row.id} row={row} currency={currency} />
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

function usePercent() {
  const format = useFormatter();
  return (fraction: string) =>
    format.number(Number(fraction), { style: "percent", maximumFractionDigits: 0 });
}

function Row({ row, currency }: { row: BuyRow; currency: string }) {
  const t = useTranslations("worthBuying");
  const language = useLanguageName();
  const money = useMoney();
  const percent = usePercent();
  const { verdict } = row;
  // A gain that something speaks against does not get the colour of one.
  const isUnsure = verdict !== "buy" && verdict !== "bid";
  // The calculation then counts a 9 as the raw price at most.
  const isNineDoubtful =
    row.nine !== null && (!row.nine.is_sure || Number(row.nine.value) > Number(row.ten.value));
  const card = { ...row, kind: "card", set_code: "" } as const;
  return (
    <li className="grid items-center gap-x-6 gap-y-3 px-4 py-3 lg:grid-cols-[minmax(0,1fr)_22rem_15rem] xl:grid-cols-[minmax(0,1fr)_34rem_19rem] 3xl:grid-cols-[minmax(0,1fr)_52rem_30rem]">
      <div className="flex items-center gap-3">
        <CardPicture
          item={{
            card,
            photo_id: null,
            picture: row.picture_url
              ? {
                  small_url: row.picture_url,
                  large_url: row.picture_url,
                  likeness: "same",
                  similar_url: "",
                }
              : null,
          }}
        />
        <div className="min-w-0">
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
      <dl className="grid grid-cols-3 gap-x-4 gap-y-2 text-sm xl:grid-cols-5">
        <Figure label={t("most")}>
          <bdi className={isUnsure ? "text-muted" : "text-base font-semibold"}>
            {Number(row.most) > 0 ? money(row.most, currency) : t("noPrice")}
          </bdi>
        </Figure>
        <Figure label={t("price")}>
          <bdi>{money(row.price, currency)}</bdi>
        </Figure>
        <Figure label={t("average")}>
          <Delta
            amount={Number(row.profit)}
            fraction={Number(row.rate)}
            currency={currency}
            isUnsure={isUnsure}
          />
        </Figure>
        <Figure
          label="PSA 10"
          note={<Delta amount={Number(row.if_ten)} currency={currency} isUnsure={isUnsure} />}
        >
          <bdi>{money(row.ten.value, currency)}</bdi>
        </Figure>
        <Figure
          label="PSA 9"
          note={<Delta amount={Number(row.if_nine)} currency={currency} isUnsure={isUnsure} />}
        >
          <bdi className={isNineDoubtful ? "text-muted" : undefined}>
            {row.nine ? money(row.nine.value, currency) : t("notKnown")}
          </bdi>
        </Figure>
      </dl>
      <div className="min-w-0 text-sm">
        <Badge tone={tones[verdict]}>{t(verdict)}</Badge>
        <ul className="mt-1 grid gap-0.5 text-xs text-muted">
          {isUnsure && verdict !== "no" && (
            <li>{t(`why_${verdict}`, { growth: percent(row.growth ?? "0") })}</li>
          )}
          <li>
            {row.needed === null
              ? t("neverPays")
              : Number(row.needed) === 0
                ? t("withoutTen")
                : t("chances", { needed: percent(row.needed), chance: percent(row.chance) })}
          </li>
          <li>{t("rate", { rate: percent(row.ten_rate), count: row.graded })}</li>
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
      </div>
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
function Method({ found: { plan, currency } }: { found: Found }) {
  const t = useTranslations("worthBuying");
  const money = useMoney();
  const percent = usePercent();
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
          <p>{t("howMost", { least: percent(plan.least_return) })}</p>
          <p>{t("howChance", { share: percent(plan.share_of_rate) })}</p>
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
