import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { Overview } from "@/features/portfolio/overview";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("collections"))("overview") };
}

export default function OverviewPage() {
  return <Overview />;
}
