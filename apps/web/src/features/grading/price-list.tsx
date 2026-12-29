"use client";

import { useQuery } from "@tanstack/react-query";
import { useFormatter, useNow, useTranslations } from "next-intl";
import type { ComponentProps } from "react";
import { useMoney } from "@/features/cards/describe";
import { priceList } from "./queries";

/** After this many days the prices may well have changed. */
const FRESH_DAYS = 180;

/** The level for members, with what the company asks for it. */
export function BulkField(props: ComponentProps<"input">) {
  const t = useTranslations("fees");
  const prices = useQuery(priceList);
  const bulk = prices.data?.levels.find((level) => level.is_for_members);
  return (
    <label className="flex cursor-pointer items-start gap-3 text-sm">
      <input type="checkbox" className="mt-0.5 size-4 shrink-0 accent-action" {...props} />
      <span>
        <span className="font-semibold">{t("bulk")}</span>
        {bulk && (
          <span className="block text-muted">
            {t("bulkHint", { cards: bulk.min_cards ?? 1, month: bulk.most_per_month ?? 0 })}
          </span>
        )}
      </span>
    </label>
  );
}

/** Every level of the company's price list, with where it was read and when. */
export function PriceListTable() {
  const t = useTranslations("fees");
  const format = useFormatter();
  const money = useMoney();
  const now = useNow();
  const prices = useQuery(priceList);
  if (!prices.data) return null;
  const { company, currency, growth, levels, read_on, url } = prices.data;
  const whole = (amount: string) =>
    format.number(Number(amount), { style: "currency", currency, maximumFractionDigits: 0 });
  const read = new Date(`${read_on}T00:00:00Z`);
  const isOld = now.getTime() - read.getTime() > FRESH_DAYS * 24 * 60 * 60 * 1000;
  return (
    <details className="text-sm">
      <summary className="min-h-8 content-center font-medium pointer-coarse:min-h-control">
        {t.rich("title", { company: () => <bdi>{company}</bdi> })}
      </summary>
      <p className="mb-3 text-muted">
        {t.rich("source", {
          day: format.dateTime(read, { dateStyle: "long", timeZone: "UTC" }),
          link: (text) => (
            <a href={url} target="_blank" rel="noreferrer" className="text-action underline">
              {text}
            </a>
          ),
        })}
      </p>
      {isOld && <p className="mb-3 font-semibold">{t("old")}</p>}
      <table className="w-full">
        <thead className="text-muted">
          <tr>
            <th scope="col" className="pe-2 pb-2 text-start text-xs font-medium">
              {t("column")}
            </th>
            <th scope="col" className="pe-2 pb-2 text-end text-xs font-medium">
              {t("fee")}
            </th>
            <th scope="col" className="pe-2 pb-2 text-end text-xs font-medium">
              {t("limit")}
            </th>
            <th scope="col" className="pb-2 text-end text-xs font-medium">
              {t("days")}
            </th>
          </tr>
        </thead>
        <tbody>
          {levels.map((level) => (
            <tr key={level.name} className="border-t border-line">
              <th scope="row" className="py-2 pe-2 text-start font-semibold">
                <bdi>{level.name}</bdi>
              </th>
              <td className="py-2 pe-2 text-end">
                <bdi>{money(level.fee, currency)}</bdi>
              </td>
              <td className="py-2 pe-2 text-end">
                {level.limit ? <bdi>{whole(level.limit)}</bdi> : t("anyValue")}
              </td>
              <td className="py-2 text-end">
                <bdi dir="ltr">{level.days.join("–")}</bdi>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <ul className="mt-3 grid list-disc gap-1 ps-5 text-muted">
        <li>{t("noteValue")}</li>
        <li>
          {t("noteGrowth", {
            above: whole(growth.above),
            step: whole(growth.step),
            fee: whole(growth.fee),
          })}
        </li>
        <li>{t("noteDays")}</li>
        <li>{t("noteMissing")}</li>
      </ul>
    </details>
  );
}
