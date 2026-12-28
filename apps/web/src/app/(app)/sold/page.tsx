import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { SoldView } from "@/features/selling/sold-view";
import { requireUser } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("selling"))("title") };
}

export default async function SoldPage() {
  const user = await requireUser();
  return <SoldView currency={user.preferences.currency} />;
}
