"use client";

import { ChevronDown } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import type { Card } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { printing, setLabel, useCopyState, useLanguageName, useMoney } from "./describe";
import { CardPicture } from "./picture";
import { groupCopies, type CopyGroup } from "./grouping";

type Choice = {
  selected: ReadonlySet<string>;
  /** Changes all of these at once. */
  onToggle: (...ids: string[]) => void;
};

/** The cards as rows. Copies that look the same share one, which opens to show each. */
export function CardList({ cards, ...choice }: Choice & { cards: readonly Card[] }) {
  return (
    <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface">
      {groupCopies(cards).map((group) => (
        <Group key={group[0].id} group={group} {...choice} />
      ))}
    </ul>
  );
}

function Group({ group, selected, onToggle }: Choice & { group: CopyGroup }) {
  const t = useTranslations("cards");
  const [open, setOpen] = useState(false);
  const [first] = group;
  if (group.length === 1) {
    return (
      <li>
        <Row
          item={first}
          isSelected={selected.has(first.id)}
          onToggle={() => onToggle(first.id)}
          label={t("select", { name: first.card.name })}
        />
      </li>
    );
  }
  const chosen = group.filter(({ id }) => selected.has(id)).length;
  return (
    <li>
      <Row
        item={first}
        isSelected={chosen === group.length}
        isPartly={chosen > 0 && chosen < group.length}
        onToggle={() => onToggle(...group.map(({ id }) => id))}
        label={t("selectCopies", { name: first.card.name, count: group.length })}
        copies={group.length}
      />
      <Button
        variant="quiet"
        aria-expanded={open}
        aria-label={t("showCopiesOf", { name: first.card.name, count: group.length })}
        onClick={() => setOpen(!open)}
        className="ms-9 mb-1 px-3"
      >
        {t("showCopies", { count: group.length })}
        <ChevronDown
          size={16}
          aria-hidden="true"
          className={cn("transition-transform", open && "rotate-180")}
        />
      </Button>
      {open && (
        <ul className="ms-9 divide-y divide-line border-s-2 border-line">
          {group.map((item, index) => (
            <li key={item.id}>
              <Row
                item={item}
                isSelected={selected.has(item.id)}
                onToggle={() => onToggle(item.id)}
                label={t("selectCopy", { name: item.card.name, number: index + 1 })}
              />
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

function Row({
  item,
  isSelected,
  isPartly = false,
  onToggle,
  label,
  copies = 1,
}: {
  item: Card;
  isSelected: boolean;
  isPartly?: boolean;
  onToggle: () => void;
  label: string;
  copies?: number;
}) {
  const t = useTranslations("cards");
  const languageName = useLanguageName();
  const copyState = useCopyState();
  const money = useMoney();
  const { card, copy_info: copy } = item;
  return (
    <div className="flex items-stretch hover:bg-raised">
      <label className="grid shrink-0 place-items-center ps-4 pe-3">
        <span className="sr-only">{label}</span>
        <input
          type="checkbox"
          className="size-5 accent-action"
          checked={isSelected}
          ref={(box) => {
            if (box) box.indeterminate = isPartly;
          }}
          onChange={onToggle}
        />
      </label>
      <Link href={`/cards/${item.id}`} className="flex min-w-0 flex-1 items-center gap-3 py-2 pe-4">
        <CardPicture item={item} />
        <span className="grid min-w-0 flex-1 gap-x-4 gap-y-0.5 sm:grid-cols-[minmax(0,5fr)_minmax(0,3fr)_minmax(0,2fr)] sm:items-center">
          <span className="min-w-0">
            <bdi className="font-semibold break-words">{card.name}</bdi>{" "}
            <bdi className="text-sm text-muted">{card.number}</bdi>
            <span className="block text-sm break-words text-muted">
              <bdi>{[printing(card), card.rarity].filter(Boolean).join(" · ")}</bdi>
            </span>
          </span>
          <span className="min-w-0 text-sm text-muted">
            <span className="line-clamp-2 break-words">
              <bdi>{setLabel(card)}</bdi>
            </span>
            {languageName(card.language)} · <bdi>{item.collection_name}</bdi>
          </span>
          <span className="flex flex-wrap justify-between gap-x-3 text-sm sm:block sm:text-end">
            <bdi>{copyState(item)}</bdi>
            {item.estimate && (
              <span className="font-semibold sm:block">
                <span className="sr-only">{t("estimate")}: </span>
                <bdi>{money(item.estimate.amount, item.estimate.currency)}</bdi>
                {copies > 1 && <span className="font-normal text-muted"> {t("each")}</span>}
              </span>
            )}
            {copy.price && (
              <span className="text-muted sm:block">
                {t("paid", { amount: money(copy.price, copy.currency) ?? "" })}
              </span>
            )}
          </span>
        </span>
      </Link>
    </div>
  );
}
