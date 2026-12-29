import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { GradedSalesView } from "@/features/graded-sales/graded-sales-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("gradedSales"))("title") };
}

export default function GradedSalesPage() {
  return <GradedSalesView />;
}
