"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button, ButtonLink } from "@/components/ui/button";
import { SelectField, TextAreaField, TextField } from "@/components/ui/field";
import { ErrorNotice } from "@/components/ui/notice";
import { printing, setLabel, useLanguageName } from "@/features/cards/describe";
import { cardDetails } from "@/features/cards/queries";
import type { Card } from "@/lib/api/client";
import { assessmentsKey, rawCards } from "./queries";
import { useCardNumbers } from "./identify/use-card-numbers";
import { ScanSaver, type SideToSave } from "./save";
import type { Reading } from "./use-scan";

const attributes = ["corners", "edges", "surface"] as const;
export const observations = ["clean", "minor", "major"] as const;
type Observation = (typeof observations)[number];

/** Attach the scan to one physical card, with what its owner saw on it. */
export function SavePanel({
  sides,
  cardId,
  onChooseCard,
}: {
  sides: SideToSave[];
  cardId: string | null;
  onChooseCard: (id: string | null) => void;
}) {
  const t = useTranslations("scan");
  const client = useQueryClient();
  const [saver] = useState(() => new ScanSaver());
  const card = useQuery({ ...cardDetails(cardId ?? ""), enabled: cardId !== null });
  const save = useMutation({
    mutationFn: (form: FormData) => {
      const seen = (name: string) => (String(form.get(name)) || null) as Observation | null;
      return saver.save(cardId!, sides, {
        corners: seen("corners"),
        edges: seen("edges"),
        surface: seen("surface"),
        notes: String(form.get("notes")),
      });
    },
    onSuccess: () => client.invalidateQueries({ queryKey: assessmentsKey(cardId!) }),
  });

  if (save.isSuccess) {
    return (
      <Panel>
        <p role="status" className="flex items-center gap-2 font-semibold">
          <Check size={18} className="text-good" aria-hidden="true" />
          {t("saved")}
        </p>
        <div className="mt-4">
          <ButtonLink href={`/cards/${cardId}`}>{t("openCard")}</ButtonLink>
        </div>
      </Panel>
    );
  }

  if (cardId === null) {
    return (
      <Panel>
        <CardPicker
          front={sides.find(({ side }) => side === "front")?.reading}
          onChoose={onChooseCard}
        />
      </Panel>
    );
  }

  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!save.isPending) save.mutate(new FormData(event.currentTarget));
  };
  return (
    <Panel>
      <ErrorNotice error={card.error} />
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-md bg-raised p-3">
        {card.data ? <CardLine card={card.data} /> : <span aria-busy="true">…</span>}
        <Button variant="secondary" onClick={() => onChooseCard(null)}>
          {t("otherCard")}
        </Button>
      </div>
      <form onSubmit={onSubmit} className="grid gap-5">
        <fieldset>
          <legend className="font-semibold">{t("whatYouSee")}</legend>
          <p className="mb-3 text-sm text-muted">{t("whatYouSeeHint")}</p>
          <div className="grid gap-4 sm:grid-cols-3">
            {attributes.map((name) => (
              <SelectField key={name} name={name} label={t(`attributes.${name}`)} defaultValue="">
                <option value="">{t("observations.none")}</option>
                {observations.map((value) => (
                  <option key={value} value={value}>
                    {t(`observations.${value}`)}
                  </option>
                ))}
              </SelectField>
            ))}
          </div>
        </fieldset>
        <TextAreaField label={t("notes")} name="notes" maxLength={2000} />
        <ErrorNotice error={save.error} />
        <div>
          <Button type="submit" busy={save.isPending} disabled={!card.data}>
            {t(save.isPending ? "saving" : "save")}
          </Button>
        </div>
      </form>
    </Panel>
  );
}

function Panel({ children }: { children: React.ReactNode }) {
  const t = useTranslations("scan");
  return (
    <section
      aria-labelledby="save-title"
      className="mt-6 rounded-xl border border-line bg-surface p-5"
    >
      <h2 id="save-title" className="label-type mb-4 text-xl">
        {t("saveTitle")}
      </h2>
      {children}
    </section>
  );
}

function CardPicker({
  front,
  onChoose,
}: {
  front: Reading | undefined;
  onChoose: (id: string) => void;
}) {
  const t = useTranslations("scan");
  const numbers = useCardNumbers(front);
  const read = numbers.data?.[0];
  // Until something is typed, search for the number that was read.
  const [typed, setTyped] = useState<string | null>(null);
  const search = typed ?? read ?? "";
  const words = search.trim();
  const found = useQuery({ ...rawCards(words), enabled: words.length > 1 });
  return (
    <div className="grid gap-4">
      <p role="status" className="text-sm">
        {numbers.isLoading && t("readingNumber")}
        {read && t("numberRead", { number: read })}
        {front && (numbers.isError || numbers.data?.length === 0) && t("numberNotRead")}
      </p>
      <TextField
        type="search"
        label={t("findYourCard")}
        hint={t("findHint")}
        value={search}
        onChange={(event) => setTyped(event.target.value)}
        autoComplete="off"
        maxLength={100}
      />
      <ErrorNotice error={found.error} />
      {words.length > 1 && found.data && (
        <>
          <ul className="grid gap-2">
            {found.data.items.map((card) => (
              <li key={card.id}>
                <button
                  type="button"
                  onClick={() => onChoose(card.id)}
                  className="min-h-14 w-full rounded-md border border-line px-3 py-2 text-start hover:bg-raised"
                >
                  <CardLine card={card} />
                </button>
              </li>
            ))}
          </ul>
          <p role="status" className="text-sm text-muted">
            {found.data.total > found.data.items.length
              ? t("moreFound", { count: found.data.total })
              : found.data.total === 0 && t("noneFound")}
          </p>
          {found.data.total === 0 && (
            <div>
              <ButtonLink href="/cards/new" variant="secondary">
                {t("addCard")}
              </ButtonLink>
            </div>
          )}
        </>
      )}
    </div>
  );
}

/** Enough to tell two copies or two printings apart. */
function CardLine({ card }: { card: Card }) {
  const language = useLanguageName();
  return (
    <span className="block min-w-0">
      <span className="block font-semibold break-words">
        <bdi>{card.card.name}</bdi> <bdi className="font-normal">{card.card.number}</bdi>
      </span>
      <span className="block text-sm text-muted">
        {[
          setLabel(card.card),
          language(card.card.language),
          printing(card.card),
          card.collection_name,
        ]
          .filter(Boolean)
          .map((part, index) => (
            <span key={index}>
              {index > 0 && " · "}
              <bdi>{part}</bdi>
            </span>
          ))}
      </span>
    </span>
  );
}
