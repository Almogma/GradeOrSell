import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { SubmissionsView } from "@/features/submissions/submissions-view";
import { requireUser } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("submissions"))("title") };
}

export default async function SubmissionsPage() {
  const user = await requireUser();
  return <SubmissionsView defaultCurrency={user.preferences.currency} />;
}
