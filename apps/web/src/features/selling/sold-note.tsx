"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useSignedMoney } from "@/features/grading/result";
import { soldPage } from "./queries";

/** One line on the overview, once something was sold. */
export function SoldNote() {
  const sold = useQuery(soldPage(1));
  if (!sold.data || sold.data.copies === 0) return null;
  return <Note {...sold.data} />;
}

function Note({
  copies,
  profit,
  currency,
}: {
  copies: number;
  profit: string | null;
  currency: string;
}) {
  const t = useTranslations("selling");
  const signed = useSignedMoney(currency);
  return (
    <p className="mb-8">
      <Link href="/sold" className="font-semibold text-action hover:underline">
        {t("note", { count: copies })}
      </Link>
      {profit !== null && (
        <>
          {" · "}
          {t("profit")} <bdi className="font-semibold">{signed(profit)}</bdi>
        </>
      )}
    </p>
  );
}
