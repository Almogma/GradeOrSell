import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { DailySummaryView } from "@/features/daily-summary/daily-summary-view";
import { requireUser } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("dailySummary"))("title") };
}

export default async function DailySummaryPage() {
  return <DailySummaryView isAdmin={(await requireUser()).role === "admin"} />;
}
