import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { WorthSellingView } from "@/features/selling/worth-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("worthSelling"))("title") };
}

export default function WorthSellingPage() {
  return <WorthSellingView />;
}
