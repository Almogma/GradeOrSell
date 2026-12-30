import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { MarketView } from "@/features/intelligence/market-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("intelligence"))("title") };
}

export default function MarketIntelligencePage() {
  return <MarketView />;
}
