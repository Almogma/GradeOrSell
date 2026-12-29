import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { MissingPricesView } from "@/features/purchases/missing-view";
import { requireUser } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("purchases"))("title") };
}

export default async function PurchasePricesPage() {
  const user = await requireUser();
  return <MissingPricesView currency={user.preferences.currency} />;
}
