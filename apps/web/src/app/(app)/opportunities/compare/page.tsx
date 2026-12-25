import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { CompareView } from "@/features/advice/compare-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("compare"))("title") };
}

export default function ComparePage() {
  return <CompareView />;
}
