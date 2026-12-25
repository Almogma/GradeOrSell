import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { AlertsView } from "@/features/alerts/alerts-view";
import { requireUser } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("alerts"))("title") };
}

export default async function AlertsPage() {
  return <AlertsView isAdmin={(await requireUser()).role === "admin"} />;
}
