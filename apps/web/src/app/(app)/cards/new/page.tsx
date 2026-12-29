import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { NewCard } from "@/features/cards/new-card";
import { requireUser } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("cards"))("add") };
}

export default async function NewCardPage() {
  const user = await requireUser();
  const t = await getTranslations("cards");
  return (
    <>
      <h1 className="font-semibold mb-4 text-3xl">{t("add")}</h1>
      <NewCard defaultCurrency={user.preferences.currency} />
    </>
  );
}
