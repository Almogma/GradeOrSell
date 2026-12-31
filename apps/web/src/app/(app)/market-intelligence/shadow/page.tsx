import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ShadowView } from "@/features/intelligence/shadow-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("shadow"))("title") };
}

export default function ShadowPage() {
  return <ShadowView />;
}
