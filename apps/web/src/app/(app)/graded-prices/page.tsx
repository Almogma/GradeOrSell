import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { GradedPricesView } from "@/features/graded-sales/prices-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("gradedPrices"))("title") };
}

export default function GradedPricesPage() {
  return <GradedPricesView />;
}
