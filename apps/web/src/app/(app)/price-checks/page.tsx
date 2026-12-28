import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { PriceChecksView } from "@/features/advice/price-checks-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("priceChecks"))("title") };
}

export default function PriceChecksPage() {
  return <PriceChecksView />;
}
