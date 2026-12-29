import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { WorthView } from "@/features/graded-sales/worth-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("worthGrading"))("title") };
}

export default function WorthGradingPage() {
  return <WorthView />;
}
