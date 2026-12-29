"use client";

import { CircleQuestionMark } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { printing, setLabel, useLanguageName, useMoney } from "@/features/cards/describe";
import { CardPicture } from "@/features/cards/picture";
import { useSignedMoney } from "@/features/grading/result";
import type { GradePrice, WorthRow } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { gains, isGainShown, toneOf, usePercent } from "./comparison";
import { Population } from "./population";

/** A card as in a display case: the picture, then what it sells for raw, as a 9 and as a 10. */
export function VaultTile({ row }: { row: WorthRow }) {
  const t = useTranslations("worthGrading");
  const prices = useTranslations("gradedPrices");
  const money = useMoney();
  const percent = usePercent();
  const language = useLanguageName();
  const { price, shares, average, average_return, needed_share, cost } = row;
  const signed = useSignedMoney(price.currency);
  const { card } = price.card;
  const [ten, nine] = price.prices;
  const raw = money(price.raw_value, price.currency);
  const facts = [language(card.language), printing(card)].filter(Boolean);
  return (
    <li className="grid min-w-0">
      <Link
        href={`/cards/${price.card.id}`}
        className="vault group flex min-w-0 flex-col p-5 text-center transition-transform motion-safe:hover:-translate-y-1 sm:p-7"
      >
        <span className="relative isolate mx-auto mb-5 block w-40 sm:w-44">
          <span aria-hidden="true" className="spotlight absolute -inset-x-14 -inset-y-10 -z-10" />
          <CardPicture item={price.card} size="tile" />
        </span>
        <span dir="auto" className="block text-3xl leading-tight font-medium break-words">
          {card.name}
        </span>
        <bdi className="mt-1 block tracking-widest text-muted">{card.number}</bdi>
        <bdi className="mt-1 block text-muted">{setLabel(card)}</bdi>
        <span className="block text-muted">
          {facts.map((fact, index) => (
            // A fact goes to the next line as a whole. Broken up, two directions mix.
            <span key={index} className="inline-block">
              {index > 0 && <span className="px-1">·</span>}
              <bdi>{fact}</bdi>
            </span>
          ))}
        </span>
        <span
          aria-hidden="true"
          className="my-4 block h-px bg-linear-to-r from-transparent via-(--gold) to-transparent"
        />
        <dl className="my-auto grid grid-cols-[1fr_1.25fr] gap-y-3">
          <div className="col-span-2 flex flex-wrap items-baseline justify-center gap-x-3">
            <dt className="text-lg tracking-wider text-muted">{prices("raw")}</dt>
            <dd className="text-2xl">{raw ? <bdi>{raw}</bdi> : prices("none")}</dd>
            {price.copies > 1 && (
              <dd className="text-muted">{prices("copies", { count: price.copies })}</dd>
            )}
          </div>
          {nine && <Grade grade={nine} row={row} share={shares?.nine} />}
          {ten && <Grade grade={ten} row={row} share={shares?.ten} isLead />}
        </dl>
        <span className="block pt-4 text-muted">
          {average && (
            <span className="mb-1 block text-lg font-semibold text-good">
              {t("average")} <bdi>{signed(average)}</bdi>
              {average_return && (
                <>
                  {" · "}
                  <bdi>{percent(average_return)}</bdi>
                </>
              )}
            </span>
          )}
          <span className="block">
            {t("cost")} <bdi>{money(cost, price.currency)}</bdi>
          </span>
          {shares && (
            <span className="block">
              {t("graded", { count: shares.graded })}
              {" · "}
              {t.rich("lower", { share: () => <bdi>{percent(shares.lower)}</bdi> })}
            </span>
          )}
          {needed_share && (
            <span className="block">
              {t.rich("needed", { share: () => <bdi>{percent(needed_share)}</bdi> })}
            </span>
          )}
        </span>
      </Link>
    </li>
  );
}

function Grade({
  grade,
  row,
  share,
  isLead = false,
}: {
  grade: GradePrice;
  row: WorthRow;
  share: string | undefined;
  isLead?: boolean;
}) {
  const t = useTranslations("gradedPrices");
  const money = useMoney();
  const { company, currency } = row.price;
  const signed = useSignedMoney(currency);
  const signedPercent = usePercent({ isSigned: true });
  const percent = usePercent();
  const { value, low, high, versus_raw, rate } = grade;
  const tone = toneOf(grade);
  const [least, most] = [money(low, currency), money(high, currency)];
  const range = least && (low === high ? least : `${least}–${most}`);
  return (
    <div className={cn("min-w-0 px-2", isLead && "border-s border-line")}>
      <dt className={cn("text-lg tracking-wider", isLead ? "text-(--gold)" : "text-muted")}>
        <bdi>{`${company} ${grade.grade}`}</bdi>
      </dt>
      <dd
        className={cn(
          "break-words",
          !value ? "text-xl text-muted" : isLead ? "text-4xl font-semibold" : "text-3xl",
        )}
      >
        <bdi className={cn(value && isLead && tone === "good" && "gilded")}>
          {value ? money(value, currency) : (range ?? t("none"))}
        </bdi>
      </dd>
      {isGainShown(grade) && (
        <dd className={cn("leading-tight font-semibold", gains[tone])}>
          <span className="sr-only">{t("afterCosts")}: </span>
          {rate !== null && (
            <bdi className={cn("block", isLead ? "text-2xl" : "text-xl")}>
              {signedPercent(rate)}
            </bdi>
          )}{" "}
          <bdi className="block text-lg">{signed(versus_raw)}</bdi>
        </dd>
      )}
      {tone === "unsure" && (
        <dd className="mt-1 flex items-center justify-center gap-1">
          <CircleQuestionMark size={14} aria-hidden="true" className="shrink-0" />
          {t("unsure")}
        </dd>
      )}
      <dd className="mt-1 tracking-wide">
        <Population count={grade.population} of="grade" isShort />
      </dd>
      {share !== undefined && (
        <dd className="text-muted">
          {t.rich("share", { grade: grade.grade, share: () => <bdi>{percent(share)}</bdi> })}
        </dd>
      )}
    </div>
  );
}
