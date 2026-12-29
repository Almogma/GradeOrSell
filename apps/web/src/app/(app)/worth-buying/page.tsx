import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { WorthBuyingView } from "@/features/buying/worth-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("worthBuying"))("title") };
}

export default function WorthBuyingPage() {
  return <WorthBuyingView />;
}
