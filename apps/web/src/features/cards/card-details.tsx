"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { AdvicePanel } from "@/features/advice/advice-panel";
import { GradingPanel } from "@/features/grading/grading-panel";
import { CertificateCheck } from "@/features/lookups/certificate-check";
import { LookupPanel } from "@/features/lookups/lookup-panel";
import { CardAssessments } from "@/features/scan/card-assessments";
import { SellButton } from "@/features/selling/sell-dialog";
import { SoldPanel } from "@/features/selling/sold-panel";
import { api, unwrap } from "@/lib/api/client";
import { gameAddress } from "@/features/games/addresses";
import { GameColor } from "@/features/games/game";
import { WorthPanel } from "@/features/graded-sales/worth-panel";
import { Market } from "@/features/market/market";
import { CardFacts } from "./card-facts";
import { CardForm } from "./card-form";
import { printing, setLabel, useCopyState } from "./describe";
import { CardPicture } from "./picture";
import { PricePanel } from "./price-panel";
import { SalesPanel } from "./sales-panel";
import { cardDetails, cardsKey, collectionList, gameList } from "./queries";

const column = "grid min-w-0 grid-cols-[minmax(0,1fr)] gap-6";

/** The button that opened the form is gone, so the keyboard continues at its heading. */
const focus = (heading: HTMLElement | null) => heading?.focus();

export function CardDetails({ id, defaultCurrency }: { id: string; defaultCurrency: string }) {
  const t = useTranslations("cards");
  const common = useTranslations("common");
  const router = useRouter();
  const client = useQueryClient();
  const copyState = useCopyState();
  const [confirming, setConfirming] = useState(false);
  const [mode, setMode] = useState<"reading" | "editing" | "saved" | "closed">("reading");
  const isEditing = mode === "editing";
  const card = useQuery(cardDetails(id));
  const games = useQuery(gameList);
  const collections = useQuery(collectionList);
  const remove = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/cards/remove", { body: { ids: [id] } })),
    onSuccess: async () => {
      router.push("/cards");
      client.removeQueries({ queryKey: cardDetails(id).queryKey });
      await client.invalidateQueries({ queryKey: cardsKey });
    },
  });

  const error = card.error ?? games.error ?? collections.error;
  if (error) return <ErrorNotice error={error} />;
  if (!card.data || !games.data || !collections.data) {
    return <Skeleton className="h-96" />;
  }
  const { game: slug, name, number, kind } = card.data.card;
  const game = games.data.find((item) => item.slug === slug);
  const isGraded = card.data.copy_info.grading_company !== null;
  const isRaw = kind === "card" && !isGraded;
  const isSold = Boolean(card.data.sold_on);
  return (
    <>
      <Link href="/cards" className="text-sm font-semibold text-action hover:underline">
        {t("back")}
      </Link>
      <GameColor game={game} className="mt-3 grid grid-cols-[minmax(0,1fr)] gap-6">
        <header className="vault grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-5 gap-y-6 p-4 sm:gap-x-8 sm:p-8">
          <div className="relative isolate lg:row-span-2">
            <span
              aria-hidden="true"
              className="spotlight pointer-events-none absolute -inset-8 -z-10 sm:-inset-16"
            />
            <CardPicture item={card.data} size="large" />
          </div>
          <div className="grid min-w-0 gap-3 self-center lg:self-start">
            <h1 className="text-4xl leading-tight font-medium break-words sm:text-6xl">
              <bdi>{name}</bdi>
            </h1>
            <p className="text-lg text-muted sm:text-xl">
              <bdi>{setLabel(card.data.card)}</bdi>
            </p>
            <p className="flex flex-wrap items-center gap-1.5 text-sm font-semibold sm:gap-2 sm:text-base">
              <Link
                href={gameAddress(slug)}
                className="game group inline-flex min-h-control items-center"
              >
                {/* As tall as its neighbours, in a link that is easy to hit. */}
                <bdi className="rounded-full border border-game/30 bg-game-soft px-2.5 py-1 text-game group-hover:border-game sm:px-3">
                  {game?.name}
                </bdi>
              </Link>
              {[number, printing(card.data.card), copyState(card.data)]
                .filter(Boolean)
                .map((fact) => (
                  <bdi
                    key={fact}
                    className="rounded-full border border-line bg-surface px-2.5 py-1 sm:px-3"
                  >
                    {fact}
                  </bdi>
                ))}
            </p>
          </div>
          {!isEditing && (
            <div className="col-span-full grid min-w-0 gap-6 lg:col-span-1 lg:col-start-2">
              {!isSold && isRaw && <WorthPanel cardId={id} />}
              <div className="flex flex-wrap items-center gap-3 border-t border-line pt-5">
                <Button
                  variant="secondary"
                  autoFocus={mode !== "reading"}
                  onClick={() => setMode("editing")}
                >
                  {t("edit")}
                </Button>
                {!isSold && <SellButton ids={[id]} currency={defaultCurrency} />}
                <ButtonLink href={`/cards/new?like=${id}`} variant="secondary">
                  {t("addSimilar")}
                </ButtonLink>
                <Button variant="quiet" className="text-danger" onClick={() => setConfirming(true)}>
                  {t("remove")}
                </Button>
                <p role="status" className="text-sm font-semibold text-good">
                  {mode === "saved" ? t("saved") : ""}
                </p>
              </div>
            </div>
          )}
        </header>
        {isEditing ? (
          <section aria-labelledby="edit-card">
            <h2
              id="edit-card"
              ref={focus}
              tabIndex={-1}
              className="font-semibold mb-3 text-lg outline-none"
            >
              {t("edit")}
            </h2>
            <CardForm
              card={card.data.card}
              copy={card.data.copy_info}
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
              onSaved={() => setMode("saved")}
            >
              <Button variant="secondary" onClick={() => setMode("closed")}>
                {common("cancel")}
              </Button>
            </CardForm>
          </section>
        ) : (
          <>
            {!isSold && <Market item={card.data} />}
            <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
              <div className={column}>
                {isSold && <SoldPanel cardId={id} currency={defaultCurrency} />}
                <CertificateCheck cardId={id} copy={card.data.copy_info} />
                {!isSold && <PricePanel cardId={id} isGraded={isGraded} />}
                <SalesPanel cardId={id} card={card.data.card} currency={defaultCurrency} />
                {!isSold && isRaw && <GradingPanel cardId={id} />}
              </div>
              <div className={column}>
                {!isSold && isRaw && <AdvicePanel cardId={id} />}
                <CardFacts item={card.data} />
                <CardAssessments cardId={id} canAdd={!isSold && isRaw} />
                {!isSold && <LookupPanel cardId={id} isSealed={kind === "sealed"} />}
              </div>
            </div>
          </>
        )}
      </GameColor>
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
    </>
  );
}
