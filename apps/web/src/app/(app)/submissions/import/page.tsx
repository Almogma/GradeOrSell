import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ResultImportView } from "@/features/result-imports/result-import-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("resultImports"))("title") };
}

export default function ResultImportPage() {
  return <ResultImportView />;
}
