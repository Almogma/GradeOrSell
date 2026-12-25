import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { CardDetails } from "@/features/cards/card-details";
import { requireUser } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("cards"))("card") };
}

export default async function CardPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser();
  return <CardDetails id={(await params).id} defaultCurrency={user.preferences.currency} />;
}
