"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { PageHeader } from "@/components/ui/page-header";
import { states } from "@/features/cards/filters";
import { collectionList, gameList, portfolio, type Part } from "@/features/cards/queries";
import { CollectionForm } from "@/features/collections/collection-form";
import { CollectionsPanel } from "@/features/collections/collections-panel";
import { GameTiles } from "@/features/games/game-tiles";
import { soldPage } from "@/features/selling/queries";
import { PriceUpdates } from "@/features/price-updates/price-updates";
import type { Collection } from "@/lib/api/client";
import { Attention } from "./attention";
import { BestToGrade } from "./best-to-grade";
import { Composition } from "./composition";
import { FirstSteps } from "./first-steps";
import { PortfolioSummary } from "./summary";
import { TopHoldings } from "./top-holdings";
import { Movers, Performance } from "./trends";

/** The state of the whole collection on one screen, or of one part of it. */
export function Overview() {
  const t = useTranslations("collections");
  const [part, setPart] = useState<Part>({});
  const [days, setDays] = useState<30 | 7 | 90 | 365>(30);
  const collections = useQuery(collectionList);
  const everything = useQuery(portfolio());
  const found = useQuery(portfolio(part));
  // Decides how many figures the first row has, so that row waits for it instead of moving.
  const sold = useQuery(soldPage(1));
  if (collections.data?.length === 0) return <Welcome />;
  const isEmpty = everything.data?.copies === 0;
  // The totals of a large collection take a while. Nothing else on the page waits for them.
  const hasPrices = !found.data || found.data.priced > 0;
  return (
    <>
      <PageHeader
        title={t("overview")}
        actions={
          collections.data &&
          !isEmpty && <PartFields part={part} collections={collections.data} onChange={setPart} />
        }
      />
      <ErrorNotice
        error={collections.error ?? everything.error ?? found.error}
        onRetry={() =>
          void Promise.all([collections, everything, found].map((one) => one.refetch()))
        }
      />
      {!collections.data ? (
        !collections.error && <Loading />
      ) : (
        <div className="grid grid-cols-[minmax(0,1fr)] gap-4">
          {everything.data && <FirstSteps portfolio={everything.data} />}
          {!isEmpty &&
            (found.data && !sold.isPending ? (
              <PortfolioSummary portfolio={found.data} part={part} />
            ) : (
              !found.error && <Skeleton className="h-72 lg:h-28" />
            ))}
          {!isEmpty && (
            <div className="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-3 3xl:grid-cols-4">
              {hasPrices && (
                <Performance
                  part={part}
                  days={days}
                  onDays={setDays}
                  className="lg:col-span-2 lg:row-span-2"
                />
              )}
              <Attention portfolio={everything.data} />
              <BestToGrade />
              {hasPrices && (
                <>
                  <Movers part={part} days={days} />
                  <TopHoldings part={part} />
                  {found.data ? (
                    <Composition portfolio={found.data} className="lg:col-span-2" />
                  ) : (
                    !found.error && <Skeleton className="h-72 lg:col-span-2" />
                  )}
                </>
              )}
              <div className="grid content-start gap-4">
                {everything.data && <GameTiles portfolio={everything.data} />}
                <PriceUpdates />
              </div>
            </div>
          )}
          <CollectionsPanel collections={collections.data} portfolio={everything.data} />
          {isEmpty && <PriceUpdates />}
        </div>
      )}
    </>
  );
}

/** Which part of the collection every number and chart is of. */
function PartFields({
  part,
  collections,
  onChange,
}: {
  part: Part;
  collections: Collection[];
  onChange: (part: Part) => void;
}) {
  const t = useTranslations("cards");
  const games = useQuery(gameList);
  const field =
    "min-h-control max-w-44 min-w-0 select-arrow truncate rounded-md border border-control/70 bg-surface ps-2.5 text-sm hover:border-control max-sm:flex-1";
  return (
    <>
      <select
        aria-label={t("collection")}
        className={field}
        value={part.collection ?? ""}
        onChange={(event) => onChange({ ...part, collection: event.target.value || undefined })}
      >
        <option value="">{t("allCollections")}</option>
        {collections.map(({ id, name }) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </select>
      <select
        aria-label={t("game")}
        className={field}
        value={part.game ?? ""}
        onChange={(event) => onChange({ ...part, game: event.target.value || undefined })}
      >
        <option value="">{t("allGames")}</option>
        {games.data?.map(({ slug, name }) => (
          <option key={slug} value={slug}>
            {name}
          </option>
        ))}
      </select>
      <select
        aria-label={t("state")}
        className={field}
        value={part.state ?? ""}
        onChange={(event) =>
          onChange({ ...part, state: states.find((state) => state === event.target.value) })
        }
      >
        <option value="">{t("allStates")}</option>
        {states.map((state) => (
          <option key={state} value={state}>
            {t(state)}
          </option>
        ))}
      </select>
    </>
  );
}

/** Before there is a collection, the one thing to do is to make one. */
function Welcome() {
  const t = useTranslations("collections");
  const [creating, setCreating] = useState(false);
  return (
    <>
      <PageHeader title={t("overview")} />
      <section className="mx-auto mt-10 max-w-lg panel p-6">
        <h2 className="text-xl font-semibold">{t("emptyTitle")}</h2>
        <p className="mt-1.5 mb-5 text-sm text-muted">{t("emptyBody")}</p>
        <div className="flex flex-wrap gap-2">
          <ButtonLink href="/import">{t("importFile")}</ButtonLink>
          <Button variant="secondary" onClick={() => setCreating(true)}>
            {t("create")}
          </Button>
        </div>
      </section>
      <Dialog open={creating} onOpenChange={setCreating} title={t("new")}>
        <CollectionForm onDone={() => setCreating(false)} />
      </Dialog>
    </>
  );
}

function Loading() {
  return (
    <div className="grid gap-4 lg:grid-cols-3" aria-busy="true">
      <Skeleton className="h-24 lg:col-span-3" />
      <Skeleton className="h-96 lg:col-span-2" />
      <Skeleton className="h-96" />
      <Skeleton className="h-72" />
      <Skeleton className="h-72" />
      <Skeleton className="h-72" />
    </div>
  );
}
