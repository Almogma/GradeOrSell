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
import { api, unwrap } from "@/lib/api/client";
import { CardForm } from "./card-form";
import { useCopyState } from "./describe";
import { PricePanel } from "./price-panel";
import { SalesPanel } from "./sales-panel";
import { cardDetails, cardsKey, collectionList, gameList } from "./queries";

export function CardDetails({ id, defaultCurrency }: { id: string; defaultCurrency: string }) {
  const t = useTranslations("cards");
  const router = useRouter();
  const client = useQueryClient();
  const copyState = useCopyState();
  const [confirming, setConfirming] = useState(false);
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
  const { name, number, kind } = card.data.card;
  const isGraded = card.data.copy_info.grading_company !== null;
  return (
    <>
      <Link href="/cards" className="text-sm font-semibold text-action hover:underline">
        {t("back")}
      </Link>
      <div className="mt-2 mb-8 flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h1 className="label-type text-3xl break-words">
          <bdi>{name}</bdi>
        </h1>
        <p className="text-muted">
          <bdi>{number}</bdi> <bdi>{copyState(card.data)}</bdi>
        </p>
      </div>
      <CertificateCheck cardId={id} copy={card.data.copy_info} />
      <PricePanel cardId={id} isGraded={isGraded} />
      {kind === "card" && !isGraded && <AdvicePanel cardId={id} />}
      <SalesPanel cardId={id} card={card.data.card} currency={defaultCurrency} />
      <LookupPanel cardId={id} isSealed={kind === "sealed"} />
      {kind === "card" && !isGraded && <GradingPanel cardId={id} />}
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
        onSaved={() => undefined}
      >
        <ButtonLink href={`/cards/new?like=${id}`} variant="secondary">
          {t("addSimilar")}
        </ButtonLink>
        <Button variant="quiet" className="text-danger" onClick={() => setConfirming(true)}>
          {t("remove")}
        </Button>
      </CardForm>
      <CardAssessments
        cardId={id}
        canAdd={card.data.card.kind === "card" && !card.data.copy_info.grading_company}
      />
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
