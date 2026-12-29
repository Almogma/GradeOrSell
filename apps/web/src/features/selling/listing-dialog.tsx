"use client";

import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { useReasons } from "@/features/advice/describe";
import { useMoney } from "@/features/cards/describe";
import { soldSearchUrl } from "@/features/cards/ebay";
import type { Card, CardInfo } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { cardListing } from "./queries";

type Listing = components["schemas"]["ListingOut"];

const SELLING_FORM = "https://www.ebay.com/sl/sell";

/** Prepares an offer to copy into eBay by hand. Nothing is published from here. */
export function ListingButton({ item }: { item: Card }) {
  const t = useTranslations("listing");
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        variant="secondary"
        aria-label={t("prepareNamed", { name: item.card.name })}
        onClick={() => setOpen(true)}
      >
        {t("prepare")}
      </Button>
      <Dialog
        open={open}
        onOpenChange={setOpen}
        title={t("heading")}
        description={t("intro")}
        isWide
      >
        <Offer id={item.id} card={item.card} />
      </Dialog>
    </>
  );
}

function Offer({ id, card }: { id: string; card: CardInfo }) {
  const t = useTranslations("listing");
  const listing = useQuery(cardListing(id));
  if (listing.isError) {
    return <ErrorNotice error={listing.error} onRetry={() => void listing.refetch()} />;
  }
  if (!listing.data) return <Skeleton className="h-96" />;
  const { title, description, ebay_condition: condition, waits_for_grade } = listing.data;
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-5">
      {waits_for_grade && (
        <p className="rounded-md bg-warn-soft px-3 py-2.5 text-sm text-warn">{t("waits")}</p>
      )}
      <Part name={t("titlePart")} text={title} note={t("length", { count: title.length })}>
        <Words>{title}</Words>
      </Part>
      <PricePart listing={listing.data} card={card} />
      <Part name={t("condition")}>
        {condition ? (
          <p className="font-medium">
            <bdi>{condition}</bdi>
          </p>
        ) : (
          <p className="text-sm text-muted">{t("conditionUnknown")}</p>
        )}
      </Part>
      <Part name={t("description")} text={description}>
        <Words>{description}</Words>
      </Part>
      <p>
        <Outside href={SELLING_FORM}>{t("openEbay")}</Outside>
      </p>
    </div>
  );
}

function PricePart({ listing, card }: { listing: Listing; card: CardInfo }) {
  const t = useTranslations("listing");
  const money = useMoney();
  const reasons = useReasons(listing.currency);
  const { suggested_price: price, estimate, net, currency } = listing;
  const search = <Outside href={soldSearchUrl(card, null)}>{t("soldSearch")}</Outside>;
  if (price !== null) {
    const left = money(net, currency);
    return (
      <Part name={t("price")} text={Number(price).toFixed(2)}>
        <p className="text-2xl font-semibold">
          <bdi>{money(price, currency)}</bdi>
        </p>
        <p className="mt-1 text-sm text-muted">
          {left ? t("priceNote", { net: left }) : t("priceNoteNoNet")}
        </p>
        {listing.is_low_for_ebay && <p className="mt-1 text-sm text-warn">{t("lowForEbay")}</p>}
        <p className="mt-1">{search}</p>
      </Part>
    );
  }
  return (
    <Part name={t("price")}>
      <p className="font-medium">{t("noPrice")}</p>
      {estimate !== null && (
        <p className="mt-1 text-sm text-muted">
          {t("estimate", { amount: money(estimate, currency) ?? "" })}
        </p>
      )}
      <ul className="mt-1 mb-1 grid list-disc gap-0.5 ps-5 text-sm text-muted">
        {listing.limits.map((limit) => (
          <li key={limit}>{t(`limit_${limit}`)}</li>
        ))}
        {reasons({ reasons: listing.doubts }).map((text) => (
          <li key={text}>{text}</li>
        ))}
      </ul>
      {search}
    </Part>
  );
}

/** One field of eBay's form, with a button when there is something to copy into it. */
function Part({
  name,
  text,
  note,
  children,
}: {
  name: string;
  text?: string;
  note?: string;
  children: ReactNode;
}) {
  return (
    <section className="min-w-0">
      <div className="mb-1.5 flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <h3 className="text-sm font-semibold">
          {name}
          {note && <span className="ms-2 text-xs font-normal text-muted">{note}</span>}
        </h3>
        {text !== undefined && <CopyButton name={name} text={text} />}
      </div>
      {children}
    </section>
  );
}

function CopyButton({ name, text }: { name: string; text: string }) {
  const t = useTranslations("listing");
  const [result, setResult] = useState<"copied" | "copyFailed">();
  const copy = async () => {
    // Refused without permission. The text can still be selected.
    const worked = await navigator.clipboard?.writeText(text).then(
      () => true,
      () => false,
    );
    setResult(worked ? "copied" : "copyFailed");
  };
  return (
    <span className="flex flex-wrap items-center gap-2">
      <span role="status" className="text-xs text-muted">
        {result && t(result)}
      </span>
      <Button
        variant="secondary"
        aria-label={t("copyNamed", { part: name })}
        onClick={() => void copy()}
      >
        {t("copy")}
      </Button>
    </span>
  );
}

/** English text for buyers, whatever the language of the page. */
function Words({ children }: { children: string }) {
  return (
    <p
      dir="ltr"
      lang="en"
      className="rounded-md border border-line bg-raised px-3 py-2.5 text-sm wrap-anywhere whitespace-pre-wrap"
    >
      {children}
    </p>
  );
}

function Outside({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="inline-flex min-h-control items-center gap-1.5 text-sm text-action hover:underline"
    >
      {children}
      <ExternalLink size={14} aria-hidden="true" />
    </a>
  );
}
