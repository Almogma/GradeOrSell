"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, EllipsisVertical, ScanLine, SquarePen, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { Menu, MenuItem, MenuLine } from "@/components/ui/menu";
import { LoadError, Skeleton } from "@/components/ui/notice";
import { Crumbs, PageHeader } from "@/components/ui/page-header";
import { useToast } from "@/components/ui/toast";
import { DecisionPanel } from "@/features/advice/decision-panel";
import { PriceTarget } from "@/features/alerts/price-target";
import { gameAddress } from "@/features/games/addresses";
import { GradingPanel } from "@/features/grading/grading-panel";
import { CertificateCheck } from "@/features/lookups/certificate-check";
import { LookupPanel } from "@/features/lookups/lookup-panel";
import { Market } from "@/features/market/market";
import { CardAssessments } from "@/features/scan/card-assessments";
import { ListingButton } from "@/features/selling/listing-dialog";
import { SellButton } from "@/features/selling/sell-dialog";
import { SoldPanel } from "@/features/selling/sold-panel";
import { HoldingPanel } from "@/features/valuation/holding-panel";
import { ValuationPanel } from "@/features/valuation/valuation-panel";
import { api, unwrap, type Card } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { CardForm } from "./card-form";
import { CopyFacts, KeyFacts } from "./card-facts";
import { useCopyState } from "./describe";
import { PricePanel } from "./price-panel";
import { cardDetails, cardsKey, collectionList, gameList } from "./queries";
import { SalesPanel } from "./sales-panel";
import { ZoomPicture } from "./zoom";

const column = "grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-4";

/** The button that opened the form is gone, so the keyboard continues at its heading. */
const focus = (heading: HTMLElement | null) => heading?.focus();

/**
 * Everything about one card, in the order of the questions: what it is and what to do with it,
 * what it is worth each way, what the market did, and only then the details.
 */
export function CardDetails({ id, defaultCurrency }: { id: string; defaultCurrency: string }) {
  const t = useTranslations("cards");
  const common = useTranslations("common");
  const toast = useToast();
  const [mode, setMode] = useState<"reading" | "editing" | "closed">("reading");
  const card = useQuery(cardDetails(id));
  const games = useQuery(gameList);
  const collections = useQuery(collectionList);

  const error = card.error ?? games.error ?? collections.error;
  if (error)
    return (
      <>
        <PageHeader crumbs={[{ href: "/cards", label: t("title") }]} title={t("card")} />
        <LoadError error={error} />
      </>
    );
  if (!card.data || !games.data || !collections.data) return <Loading />;
  const item = card.data;
  const { game: slug, kind } = item.card;
  const game = games.data.find((one) => one.slug === slug);
  const isGraded = item.copy_info.grading_company !== null;
  const isRaw = kind === "card" && !isGraded;
  const isSold = Boolean(item.sold_on);
  const crumbs = (
    <Crumbs
      items={[
        { href: "/cards", label: t("title") },
        { href: gameAddress(slug), label: <bdi>{game?.name}</bdi> },
      ]}
    />
  );
  if (mode === "editing") {
    return (
      <>
        {crumbs}
        <section aria-labelledby="edit-card" className="max-w-3xl">
          <h1
            id="edit-card"
            ref={focus}
            tabIndex={-1}
            className="mb-4 text-3xl font-semibold wrap-anywhere outline-none"
          >
            {t("editNamed", { name: item.card.name })}
          </h1>
          <CardForm
            card={item.card}
            copy={item.copy_info}
            games={games.data}
            collections={collections.data}
            defaultCurrency={defaultCurrency}
            submitLabel={t("saveCard")}
            save={({ card, copy_info }) =>
              unwrap(
                api.PUT("/api/v1/cards/{card_id}", {
                  params: { path: { card_id: id } },
                  body: { card, copy_info },
                }),
              )
            }
            onSaved={() => {
              setMode("closed");
              toast(t("saved"));
            }}
          >
            <Button variant="secondary" onClick={() => setMode("closed")}>
              {common("cancel")}
            </Button>
          </CardForm>
        </section>
      </>
    );
  }
  return (
    <>
      {crumbs}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[minmax(0,1fr)_23rem] xl:grid-rows-[auto_1fr] xl:gap-x-4">
          <header className="grid min-w-0 grid-cols-[7.5rem_minmax(0,1fr)] content-start items-start gap-x-4 gap-y-4 sm:grid-cols-[12rem_minmax(0,1fr)] sm:gap-x-5 3xl:grid-cols-[15rem_minmax(0,1fr)]">
            <ZoomPicture item={item} />
            <div className="contents sm:grid sm:min-w-0 sm:content-start sm:gap-4">
              <div className="min-w-0">
                <Name item={item} />
                <div className="mt-3 max-sm:hidden">
                  <Actions
                    item={item}
                    currency={defaultCurrency}
                    hasFocus={mode === "closed"}
                    onEdit={() => setMode("editing")}
                  />
                </div>
              </div>
              <div className="col-span-full sm:hidden">
                <Actions
                  item={item}
                  currency={defaultCurrency}
                  hasFocus={false}
                  onEdit={() => setMode("editing")}
                />
              </div>
              <KeyFacts item={item} className="col-span-full" />
            </div>
          </header>
          <div className={cn(column, "xl:col-start-2 xl:row-span-2 xl:row-start-1")}>
            {isSold ? (
              <SoldPanel cardId={id} currency={defaultCurrency} />
            ) : isRaw ? (
              <DecisionPanel cardId={id} />
            ) : (
              <>
                <HoldingPanel item={item} />
                <CertificateCheck cardId={id} copy={item.copy_info} />
              </>
            )}
            {!isSold && !isGraded && <PriceTarget cardId={id} />}
          </div>
          {!isSold && isRaw && <ValuationPanel cardId={id} />}
        </div>
        {!isSold && <Market item={item} />}
        <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_23rem]">
          <div className={column}>
            <SalesPanel
              cardId={id}
              card={item.card}
              currency={defaultCurrency}
              hasMarket={!isSold}
            />
            {!isSold && isRaw && <GradingPanel cardId={id} />}
          </div>
          <div className={cn(column, "md:max-xl:grid-cols-2")}>
            {!isSold && <PricePanel cardId={id} isGraded={isGraded} />}
            <CopyFacts item={item} />
            <CardAssessments cardId={id} canAdd={!isSold && isRaw} />
            {!isSold && <LookupPanel cardId={id} isSealed={kind === "sealed"} />}
          </div>
        </div>
      </div>
    </>
  );
}

function Name({ item }: { item: Card }) {
  const t = useTranslations("cards");
  const copyState = useCopyState();
  const { card } = item;
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight wrap-anywhere sm:text-4xl">
        <bdi>{card.name}</bdi>
      </h1>
      <p className="mt-1 text-sm wrap-anywhere text-muted sm:text-base">
        <bdi>{[card.number, card.set_name || card.set_code].filter(Boolean).join(" · ")}</bdi>
      </p>
      <p className="mt-2 flex flex-wrap gap-1.5">
        <Badge tone={item.copy_info.grading_company ? "accent" : "neutral"}>
          <bdi>{copyState(item)}</bdi>
        </Badge>
        {card.artwork !== "Standard" && (
          <Badge>
            <bdi>{card.artwork}</bdi>
          </Badge>
        )}
        {card.is_promo && <Badge>{t("promo")}</Badge>}
        {item.sold_on && <Badge tone="warn">{t("isSold")}</Badge>}
      </p>
    </>
  );
}

function Actions({
  item,
  currency,
  hasFocus,
  onEdit,
}: {
  item: Card;
  currency: string;
  hasFocus: boolean;
  onEdit: () => void;
}) {
  const t = useTranslations("cards");
  const toast = useToast();
  const router = useRouter();
  const client = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const { id } = item;
  const isRaw = item.card.kind === "card" && item.copy_info.grading_company === null;
  const remove = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/cards/remove", { body: { ids: [id] } })),
    onSuccess: async () => {
      toast(t("removed", { count: 1 }));
      router.push("/cards");
      client.removeQueries({ queryKey: cardDetails(id).queryKey });
      await client.invalidateQueries({ queryKey: cardsKey });
    },
  });
  return (
    <div className="flex flex-wrap items-center gap-2">
      {!item.sold_on && <SellButton ids={[id]} currency={currency} />}
      {isRaw && !item.sold_on && <ListingButton item={item} />}
      <Button variant="secondary" autoFocus={hasFocus} onClick={onEdit}>
        <SquarePen size={15} aria-hidden="true" />
        {t("edit")}
      </Button>
      <Menu
        align="start"
        trigger={
          <Button variant="secondary" size="icon" aria-label={t("moreActions")}>
            <EllipsisVertical size={16} aria-hidden="true" />
          </Button>
        }
      >
        {isRaw && !item.sold_on && (
          <MenuItem asChild>
            <Link href={`/scan?card=${id}`}>
              <ScanLine size={16} aria-hidden="true" />
              {t("scan")}
            </Link>
          </MenuItem>
        )}
        <MenuItem asChild>
          <Link href={`/cards/new?like=${id}`}>
            <Copy size={16} aria-hidden="true" />
            {t("addSimilar")}
          </Link>
        </MenuItem>
        <MenuLine />
        <MenuItem className="text-danger" onSelect={() => setConfirming(true)}>
          <Trash2 size={16} aria-hidden="true" />
          {t("remove")}
        </MenuItem>
      </Menu>
      <Confirm
        open={confirming}
        onClose={() => setConfirming(false)}
        title={t("removeQuestion", { count: 1 })}
        body={t("removeBody")}
        action={t("remove")}
        onConfirm={() => remove.mutate()}
        busy={remove.isPending}
        error={remove.error}
      />
    </div>
  );
}

/** The shape of the page while it loads, so that nothing jumps. */
function Loading() {
  return (
    <div className="grid gap-4">
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_23rem]">
        <div className="grid grid-cols-[7.5rem_minmax(0,1fr)] gap-5 sm:grid-cols-[12rem_minmax(0,1fr)]">
          <Skeleton className="aspect-[63/88]" />
          <Skeleton className="h-40" />
        </div>
        <Skeleton className="h-96" />
      </div>
      <Skeleton className="h-80" />
      <Skeleton className="h-96" />
    </div>
  );
}
