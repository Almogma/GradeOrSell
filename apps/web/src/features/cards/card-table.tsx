"use client";

import { ChevronDown } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { stateOf } from "@/features/graded-sales/gain";
import { GradeValue, GradingState } from "@/features/graded-sales/grade-price";
import type { Card, CardPrices } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { printing, setLabel, useCopyState, useLanguageName, useMoney } from "./describe";
import { groupCopies, type CopyGroup } from "./grouping";
import { Movement } from "./movement";
import { CardPicture } from "./picture";

type Prices = ReadonlyMap<string, CardPrices> | undefined;
/** Those that also show where there is no room for their columns. */
type Grades = readonly (9 | 10)[];
type Choice = {
  selected: ReadonlySet<string>;
  /** Changes all of these at once. */
  onToggle: (...ids: string[]) => void;
};

/** Less room shows fewer columns, and never a table that scrolls sideways. */
const from = {
  small: "max-sm:hidden",
  medium: "max-lg:hidden",
  wide: "max-xl:hidden",
  widest: "max-3xl:hidden",
};

/** The cards as dense rows. Copies that look the same share one, which opens to show each. */
export function CardTable({
  cards,
  prices,
  grades,
  selectAll,
  ...choice
}: Choice & {
  cards: readonly Card[];
  prices: Prices;
  grades: Grades;
  selectAll: ReactNode;
}) {
  const t = useTranslations("cards");
  const company = prices?.values().next().value?.company ?? "PSA";
  const head = "sticky top-13 z-10 bg-raised px-2 py-2 text-xs font-medium text-muted last:pe-4";
  const columns = [
    { name: t("card"), look: "text-start" },
    { name: t("condition"), look: cn("text-start", from.medium) },
    { name: t("collection"), look: cn("text-start", from.widest) },
    { name: t("price"), look: cn("text-end", from.wide) },
    { name: t("value"), look: "text-end" },
    { name: t("change30"), look: cn("text-end", from.small) },
    { name: `${company} 9`, look: cn("text-end", from.medium) },
    { name: `${company} 10`, look: cn("text-end", from.medium) },
    { name: t("grading"), look: cn("text-start", from.wide) },
  ];
  return (
    <div className="panel">
      <table className="w-full text-sm">
        <caption className="sr-only">{t("title")}</caption>
        <thead>
          <tr>
            <th scope="col" className={cn(head, "w-11 rounded-ss-xl ps-4")}>
              {selectAll}
            </th>
            {columns.map(({ name, look }) => (
              <th key={name} scope="col" className={cn(head, "last:rounded-se-xl", look)}>
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {groupCopies(cards).map((group) => (
            <Group key={group[0].id} group={group} prices={prices} grades={grades} {...choice} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Group({
  group,
  prices,
  grades,
  selected,
  onToggle,
}: Choice & { group: CopyGroup; prices: Prices; grades: Grades }) {
  const t = useTranslations("cards");
  const [open, setOpen] = useState(false);
  const [first] = group;
  if (group.length === 1) {
    return (
      <Row
        item={first}
        prices={prices?.get(first.id)}
        grades={grades}
        isSelected={selected.has(first.id)}
        onToggle={() => onToggle(first.id)}
        label={t("select", { name: first.card.name })}
      />
    );
  }
  const chosen = group.filter(({ id }) => selected.has(id)).length;
  return (
    <>
      <Row
        item={first}
        prices={prices?.get(first.id)}
        grades={grades}
        isSelected={chosen === group.length}
        isPartly={chosen > 0 && chosen < group.length}
        onToggle={() => onToggle(...group.map(({ id }) => id))}
        label={t("selectCopies", { name: first.card.name, count: group.length })}
        copies={
          <button
            type="button"
            aria-expanded={open}
            aria-label={t("showCopiesOf", { name: first.card.name, count: group.length })}
            onClick={() => setOpen(!open)}
            className="relative z-1 inline-flex min-h-6 items-center gap-1 rounded-sm bg-raised px-1.5 text-xs font-medium hover:bg-line pointer-coarse:min-h-9"
          >
            × {group.length}
            <ChevronDown
              size={13}
              aria-hidden="true"
              className={cn("transition-transform", open && "rotate-180")}
            />
          </button>
        }
      />
      {open &&
        group.map((item, index) => (
          <Row
            key={item.id}
            item={item}
            prices={prices?.get(item.id)}
            grades={grades}
            isSelected={selected.has(item.id)}
            onToggle={() => onToggle(item.id)}
            label={t("selectCopy", { name: item.card.name, number: index + 1 })}
            isInside
          />
        ))}
    </>
  );
}

function Row({
  item,
  prices,
  grades,
  isSelected,
  isPartly = false,
  isInside = false,
  onToggle,
  label,
  copies,
}: {
  item: Card;
  prices: CardPrices | undefined;
  grades: Grades;
  isSelected: boolean;
  isPartly?: boolean;
  /** One of the copies of the row above. */
  isInside?: boolean;
  onToggle: () => void;
  label: string;
  copies?: ReactNode;
}) {
  const t = useTranslations("cards");
  const languageName = useLanguageName();
  const copyState = useCopyState();
  const money = useMoney();
  const { card, copy_info: copy, estimate } = item;
  const [ten, nine] = prices?.prices ?? [];
  const isAssessed = Boolean(copy.condition ?? copy.grading_company) || card.kind === "sealed";
  const paid = money(copy.price, copy.currency);
  const cell = "px-2 py-1.5 last:pe-4";
  const none = <span className="text-muted">–</span>;
  return (
    <tr
      className={cn(
        "relative border-t border-line transition-colors",
        isSelected
          ? "bg-action-soft"
          : isInside
            ? "bg-raised/40 hover:bg-raised"
            : "hover:bg-raised",
      )}
    >
      <td className="w-11 p-0">
        <label className="relative z-1 grid min-h-12 place-items-center ps-2">
          <span className="sr-only">{label}</span>
          <input
            type="checkbox"
            className="size-4 accent-action"
            checked={isSelected}
            ref={(box) => {
              if (box) box.indeterminate = isPartly;
            }}
            onChange={onToggle}
          />
        </label>
      </td>
      <th scope="row" className={cn(cell, "text-start font-normal", isInside && "ps-8")}>
        <span className="flex items-center gap-3">
          <span className="w-8 shrink-0">
            <CardPicture item={item} size="tiny" />
          </span>
          <span className="min-w-0">
            <span className="flex flex-wrap items-center gap-x-1.5">
              {/* The whole row leads to the card, and the name is what a reader hears. */}
              <Link
                href={`/cards/${item.id}`}
                className="font-medium wrap-anywhere after:absolute after:inset-0"
              >
                <bdi>{card.name}</bdi>
              </Link>
              <bdi className="text-xs inline-block max-w-full text-muted">{card.number}</bdi>
              {copies}
            </span>
            <span className="cut-end line-clamp-1 text-xs wrap-anywhere text-muted">
              {/* One text, so that the dots keep their places when the last word is Hebrew. */}
              {[setLabel(card), printing(card), card.rarity, languageName(card.language)]
                .filter(Boolean)
                .join(" · ")}
            </span>
            {prices &&
              grades.map((grade) => (
                <span
                  key={grade}
                  className="mt-0.5 flex flex-wrap items-center gap-x-1.5 text-xs lg:hidden"
                >
                  <bdi className="text-muted">{`${prices.company} ${grade}`}</bdi>
                  <GradeValue
                    grade={grade === 9 ? nine : ten}
                    currency={prices.currency}
                    className="inline-flex items-center gap-x-1.5"
                  />
                </span>
              ))}
            {isAssessed && (
              <span className="block text-xs text-muted lg:hidden">
                <bdi>{copyState(item)}</bdi>
              </span>
            )}
          </span>
        </span>
      </th>
      <td className={cn(cell, "whitespace-nowrap", from.medium, !isAssessed && "text-muted")}>
        <bdi>{copyState(item)}</bdi>
      </td>
      <td className={cn(cell, from.widest)}>
        <bdi>{item.collection_name}</bdi>
      </td>
      <td className={cn(cell, "text-end", from.wide)}>{paid ? <bdi>{paid}</bdi> : none}</td>
      <td className={cn(cell, "text-end font-semibold")}>
        {estimate ? <bdi>{money(estimate.amount, estimate.currency)}</bdi> : none}
        <Movement item={item} className="block text-xs sm:hidden" />
      </td>
      <td className={cn(cell, "text-end", from.small)}>
        {item.movement ? <Movement item={item} /> : none}
      </td>
      {[nine, ten].map((grade, index) => (
        <td key={index} className={cn(cell, "text-end", from.medium)}>
          <GradeValue grade={grade} currency={prices?.currency ?? "USD"} />
        </td>
      ))}
      <td className={cn(cell, from.wide)}>
        {prices ? <GradingState state={stateOf(prices)} company={prices.company} /> : none}
        <span className="sr-only">{prices ? "" : t("notGradable")}</span>
      </td>
    </tr>
  );
}
