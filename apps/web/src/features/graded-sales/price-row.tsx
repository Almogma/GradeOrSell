import Link from "next/link";
import type { ReactNode } from "react";
import { CardLine } from "@/features/cards/card-line";
import type { GradedPriceRow } from "@/lib/api/client";
import { PriceTrio } from "./grade-price";

/** One card with its three prices side by side. `children` is what follows from them. */
export function PriceRow({ price, children }: { price: GradedPriceRow; children: ReactNode }) {
  return (
    <li>
      <Link
        href={`/cards/${price.card.id}`}
        className="grid items-center gap-x-6 gap-y-3 px-4 py-3 transition-colors hover:bg-raised lg:grid-cols-[minmax(0,1fr)_20rem_11rem] xl:grid-cols-[minmax(0,1fr)_29rem_12rem] 2xl:grid-cols-[minmax(0,1fr)_32rem_16rem] 3xl:grid-cols-[minmax(0,1fr)_54rem_20rem]"
      >
        <CardLine card={price.card} copies={price.copies} />
        <PriceTrio prices={price} population={price.population} hasDetails />
        <div className="min-w-0 text-sm">{children}</div>
      </Link>
    </li>
  );
}
