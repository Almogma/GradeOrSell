import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { CardsView } from "@/features/cards/cards-view";
import { requireUser } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("cards"))("title") };
}

export default async function CardsPage() {
  const user = await requireUser();
  return <CardsView currency={user.preferences.currency} />;
}
