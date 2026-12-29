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
import { CardFacts } from "./card-facts";
import { CardForm } from "./card-form";
import { useCopyState } from "./describe";
import { CardPicture, PictureNote } from "./picture";
import { PricePanel } from "./price-panel";
import { SalesPanel } from "./sales-panel";
import { cardDetails, cardsKey, collectionList, gameList } from "./queries";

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
    return <Skeleton className="h-96 max-w-3xl" />;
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
      <div className="mt-3 mb-8 flex items-center gap-4 sm:gap-6">
        <CardPicture item={card.data} size="large" />
        <div className="grid min-w-0 gap-2">
          <h1 className="label-type text-3xl break-words">
            <bdi>{name}</bdi>
          </h1>
          <p className="text-muted">
            <Link href={gameAddress(slug)} className="font-semibold text-action hover:underline">
              <bdi>{game?.name}</bdi>
            </Link>{" "}
            ·{" "}
            {number && (
              <>
                <bdi>{number}</bdi> ·{" "}
              </>
            )}
            <bdi>{copyState(card.data)}</bdi>
          </p>
          <PictureNote picture={card.data.picture} />
        </div>
      </div>
      {isEditing ? (
        <section aria-labelledby="edit-card">
          <h2
            id="edit-card"
            ref={focus}
            tabIndex={-1}
            className="label-type mb-6 text-2xl outline-none"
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
          {isSold && <SoldPanel cardId={id} currency={defaultCurrency} />}
          <CertificateCheck cardId={id} copy={card.data.copy_info} />
          {!isSold && <PricePanel cardId={id} isGraded={isGraded} />}
          {!isSold && isRaw && <AdvicePanel cardId={id} />}
          <CardFacts
            item={card.data}
            actions={
              <>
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
              </>
            }
          />
          <SalesPanel cardId={id} card={card.data.card} currency={defaultCurrency} />
          {!isSold && <LookupPanel cardId={id} isSealed={kind === "sealed"} />}
          {!isSold && isRaw && <GradingPanel cardId={id} />}
          <CardAssessments cardId={id} canAdd={!isSold && isRaw} />
        </>
      )}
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
