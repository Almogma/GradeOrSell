import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { HealthView } from "@/features/intelligence/health-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("health"))("title") };
}

export default function HealthPage() {
  return <HealthView />;
}
