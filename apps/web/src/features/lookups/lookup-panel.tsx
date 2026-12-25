"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { lookup, lookups, type Found, type WantedGrade } from "./queries";

const places = {
  ebay: { label: "at_ebay", note: "askingNote" },
  ebay_sold: { label: "at_ebay_sold", note: "soldNote" },
  pricecharting: { label: "at_pricecharting", note: "estimateNote" },
} as const;

type Place = keyof typeof places;

const isPlace = (key: string): key is Place => Object.hasOwn(places, key);

/** Asks outside sources about this card, only when the user wants to know. */
export function LookupPanel({ cardId, isSealed }: { cardId: string; isSealed: boolean }) {
  const t = useTranslations("lookups");
  const available = useQuery(lookups);
  const [grade, setGrade] = useState<WantedGrade>("raw");
  const [place, setPlace] = useState<Place | null>(null);
  const shown = available.data?.places.map(({ key }) => key).filter(isPlace) ?? [];
  if (shown.length === 0) return null;
  return (
    <section
      aria-labelledby="lookup-title"
      className="mb-8 max-w-3xl rounded-xl border border-line bg-surface p-5"
    >
      <h2 id="lookup-title" className="font-semibold">
        {t("title")}
      </h2>
      <p className="mt-1 text-sm text-muted">{t("intro")}</p>
      <div className="mt-4 flex flex-wrap items-end gap-3">
        {!isSealed && (
          <div className="w-32">
            <SelectField
              label={t("grade")}
              value={grade}
              onChange={(event) => setGrade(event.target.value as WantedGrade)}
            >
              <option value="raw">{t("raw")}</option>
              <option value="9">PSA 9</option>
              <option value="10">PSA 10</option>
            </SelectField>
          </div>
        )}
        {shown.map((key) => (
          <Button
            key={key}
            variant="secondary"
            aria-pressed={place === key}
            onClick={() => setPlace(key)}
          >
            {t(places[key].label)}
          </Button>
        ))}
      </div>
      {place && <Results key={place} cardId={cardId} place={place} grade={grade} />}
    </section>
  );
}

function Results({ cardId, place, grade }: { cardId: string; place: Place; grade: WantedGrade }) {
  const t = useTranslations("lookups");
  const found = useQuery(lookup(cardId, place, grade));
  if (found.isPending) return <Skeleton className="mt-4 h-24" />;
  if (found.isError) return <ErrorNotice error={found.error} />;
  return (
    <div className="mt-4" role="status">
      <p className="text-sm text-muted">{t(places[place].note)}</p>
      {found.data.length === 0 ? (
        <p className="mt-3">{t("nothing")}</p>
      ) : (
        <ul className="mt-3 divide-y divide-line">
          {found.data.map((item, index) => (
            <Row key={`${item.url} ${index}`} item={item} />
          ))}
        </ul>
      )}
    </div>
  );
}

function Row({ item }: { item: Found }) {
  const format = useFormatter();
  const describe = useDescription();
  return (
    <li className="flex items-start justify-between gap-4 py-3">
      <span className="min-w-0">
        <a
          href={item.url}
          target="_blank"
          rel="noreferrer"
          className="font-semibold break-words text-action hover:underline"
        >
          <bdi>{item.title}</bdi>
        </a>
        <span className="block text-sm text-muted">{describe(item)}</span>
      </span>
      <span className="shrink-0 font-semibold">
        {format.number(Number(item.amount), { style: "currency", currency: item.currency })}
      </span>
    </li>
  );
}

function useDescription() {
  const t = useTranslations("lookups");
  const format = useFormatter();
  return ({ kind, at, grade }: Found) => {
    const date = at ? format.dateTime(new Date(at), { dateStyle: "medium" }) : "";
    switch (kind) {
      case "asking":
        return t("asking");
      case "auction":
        return date ? t("auction", { date }) : t("auctionOpen");
      case "sold":
        return t("sold", { date });
      case "estimate":
        return grade ? t("estimateGrade", { grade }) : t("estimateRaw");
    }
  };
}
