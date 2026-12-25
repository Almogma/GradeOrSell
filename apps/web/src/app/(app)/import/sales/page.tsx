import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { SaleImportView } from "@/features/sale-imports/sale-import-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("saleImports"))("title") };
}

export default function SaleImportPage() {
  return <SaleImportView />;
}
