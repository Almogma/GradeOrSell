import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { OpportunitiesView } from "@/features/advice/opportunities-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("advice"))("title") };
}

export default function OpportunitiesPage() {
  return <OpportunitiesView />;
}
