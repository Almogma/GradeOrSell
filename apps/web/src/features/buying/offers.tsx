"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Picture } from "@/features/cards/picture";
import type { components } from "@/lib/api/schema";
import { offersOf } from "./queries";

type Offer = components["schemas"]["SaleOffer"];

/** What eBay offers of one card at this moment, against the most to pay for it in dollars. */
export function Offers({ id, most, allUrl }: { id: string; most: number; allUrl: string }) {
  const t = useTranslations("worthBuying");
  const found = useQuery(offersOf(id));
  if (found.isPending) return <Skeleton className="h-24" />;
  if (found.isError)
    return <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />;
  return (
    <section aria-label={t("offers")} className="rounded-lg bg-raised p-3">
      <p className="text-xs text-muted">{t("offersNote")}</p>
      {found.data.length === 0 ? (
        <p className="mt-2 text-sm">{t("offersNone")}</p>
      ) : (
        <ul className="mt-1 divide-y divide-line">
          {found.data.map((offer, index) => (
            <Row key={`${offer.url} ${index}`} offer={offer} most={most} />
          ))}
        </ul>
      )}
      <a
        href={allUrl}
        target="_blank"
        rel="noreferrer"
        className="inline-flex min-h-control items-center gap-1 text-sm text-action hover:underline lg:min-h-7"
      >
        {t("offersAll")}
        <ExternalLink size={12} aria-hidden="true" />
      </a>
    </section>
  );
}

function Row({ offer, most }: { offer: Offer; most: number }) {
  const t = useTranslations("worthBuying");
  const format = useFormatter();
  const places = new Intl.DisplayNames([useLocale()], { type: "region" });
  const ends =
    offer.at && format.dateTime(new Date(offer.at), { dateStyle: "medium", timeStyle: "short" });
  const amount = Number(offer.amount);
  // A bid can still rise, and a doubt has to be settled first.
  const fits =
    offer.kind === "asking" &&
    offer.doubts.length === 0 &&
    offer.currency === "USD" &&
    amount <= most;
  return (
    <li className="flex items-start gap-3 py-2.5">
      <span className="grid aspect-square w-16 shrink-0 place-items-center overflow-hidden rounded-md bg-surface">
        <Picture addresses={offer.picture_url ? [offer.picture_url] : []} />
      </span>
      <span className="min-w-0 flex-1 text-sm">
        <a
          href={offer.url}
          target="_blank"
          rel="noreferrer"
          className="wrap-anywhere text-action hover:underline"
        >
          <bdi>{offer.title}</bdi>
        </a>
        <span className="block text-xs text-muted">
          {offer.kind === "asking"
            ? t("asking")
            : ends
              ? t("auction", { date: ends })
              : t("auctionOpen")}
          {offer.country && <> · {places.of(offer.country)}</>}
        </span>
        {offer.doubts.length > 0 && (
          <span className="block text-xs">
            <span className="font-semibold">{t("doubt")}:</span>{" "}
            {offer.doubts.map((doubt) => t(`doubt_${doubt}`)).join(", ")}
          </span>
        )}
      </span>
      <span className="grid shrink-0 justify-items-end gap-1 text-sm font-semibold">
        <bdi>{format.number(amount, { style: "currency", currency: offer.currency })}</bdi>
        {fits && <Badge tone="good">{t("offersFit")}</Badge>}
      </span>
    </li>
  );
}
