"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { type ReactNode, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Picture } from "@/features/cards/picture";
import type { components } from "@/lib/api/schema";
import { offersOf } from "./queries";

type Offer = components["schemas"]["SaleOffer"];

/** What eBay offers of one card at this moment, against the most to pay for it in dollars. */
export function Offers({
  id,
  most,
  allUrl,
  soldUrl,
  grade = "raw",
}: {
  id: string;
  most: number;
  allUrl: string;
  soldUrl: string;
  /** Raw copies, or those that have a PSA 10 already. */
  grade?: "raw" | "10";
}) {
  const [showsOthers, setShowsOthers] = useState(false);
  const t = useTranslations("worthBuying");
  const found = useQuery(offersOf(id, grade));
  const isTen = grade === "10";
  const fits = t(isTen ? "offersFitTen" : "offersFit");
  if (found.isPending) return <Skeleton className="h-24" />;
  if (found.isError)
    return <ErrorNotice error={found.error} onRetry={() => void found.refetch()} />;
  const exact = found.data.filter((offer) => offer.is_exact);
  const others = found.data.filter((offer) => !offer.is_exact);
  return (
    <section aria-label={t("offers")} className="rounded-lg bg-raised p-3">
      <p className="text-xs text-muted">{t("offersNote")}</p>
      {exact.length === 0 ? (
        <p className="mt-2 text-sm">{t(isTen ? "offersNoneTen" : "offersNone")}</p>
      ) : (
        <Rows offers={exact} most={most} fits={fits} />
      )}
      {others.length > 0 && (
        <div className="mt-2">
          <Button
            variant="secondary"
            aria-expanded={showsOthers}
            onClick={() => setShowsOthers(!showsOthers)}
          >
            {showsOthers ? t("offersHideOthers") : t("offersOthers", { count: others.length })}
          </Button>
          {showsOthers && <Rows offers={others} most={most} fits={fits} />}
        </div>
      )}
      <p className="mt-1 flex flex-wrap gap-x-4">
        <Out href={allUrl}>{t("offersAll")}</Out>
        <Out href={soldUrl}>{t(isTen ? "offersSoldTen" : "offersSold")}</Out>
      </p>
    </section>
  );
}

function Out({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="inline-flex min-h-control items-center gap-1 text-sm text-action hover:underline lg:min-h-7"
    >
      {children}
      <ExternalLink size={12} aria-hidden="true" />
    </a>
  );
}

function Rows({ offers, most, fits }: { offers: Offer[]; most: number; fits: string }) {
  return (
    <ul className="mt-1 divide-y divide-line">
      {offers.map((offer, index) => (
        <Row key={`${offer.url} ${index}`} offer={offer} most={most} fits={fits} />
      ))}
    </ul>
  );
}

function Row({ offer, most, fits }: { offer: Offer; most: number; fits: string }) {
  const t = useTranslations("worthBuying");
  const format = useFormatter();
  const places = new Intl.DisplayNames([useLocale()], { type: "region" });
  const ends =
    offer.at && format.dateTime(new Date(offer.at), { dateStyle: "medium", timeStyle: "short" });
  const amount = Number(offer.amount);
  // A bid can still rise, and a doubt has to be settled first.
  const isFit =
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
        {isFit && <Badge tone="good">{fits}</Badge>}
      </span>
    </li>
  );
}
