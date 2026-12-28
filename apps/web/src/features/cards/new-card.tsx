"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useRouter, useSearchParams } from "next/navigation";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { api, unwrap, type CardInfo } from "@/lib/api/client";
import { CardForm, NeedCollection } from "./card-form";
import { languages } from "./options";
import { cardDetails, collectionList, gameList } from "./queries";

/** Starts empty, from another card with `?like=`, or from a card of a checklist. */
export function NewCard({ defaultCurrency }: { defaultCurrency: string }) {
  const t = useTranslations("cards");
  const router = useRouter();
  const params = useSearchParams();
  const like = params.get("like");
  const template = useQuery({ ...cardDetails(like ?? ""), enabled: like !== null });
  const games = useQuery(gameList);
  const collections = useQuery(collectionList);

  const error = games.error ?? collections.error ?? template.error;
  if (error) return <ErrorNotice error={error} />;
  if (!games.data || !collections.data || (like && !template.data)) {
    return <Skeleton className="h-96 max-w-3xl" />;
  }
  if (collections.data.length === 0) return <NeedCollection />;
  return (
    <CardForm
      card={template.data?.card ?? readCard(params)}
      copy={template.data && { collection_id: template.data.copy_info.collection_id }}
      games={games.data}
      collections={collections.data}
      defaultCurrency={defaultCurrency}
      withQuantity
      submitLabel={t("add")}
      save={(body) => unwrap(api.POST("/api/v1/cards", { body }))}
      onSaved={() => router.push("/cards")}
    />
  );
}

const prefilled = ["game", "set_name", "number", "name", "rarity"] as const;

/** The form shows it before anything is saved, and the API checks it. */
function readCard(params: Pick<URLSearchParams, "get">): Partial<CardInfo> {
  return {
    ...Object.fromEntries(prefilled.map((name) => [name, params.get(name) ?? undefined])),
    language: languages.find((code) => code === params.get("language")),
  };
}
