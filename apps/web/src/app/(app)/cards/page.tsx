import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { CardsView } from "@/features/cards/cards-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("cards"))("title") };
}

export default function CardsPage() {
  return <CardsView />;
}
