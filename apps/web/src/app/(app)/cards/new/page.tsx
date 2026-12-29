import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { PageHeader } from "@/components/ui/page-header";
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
      <PageHeader crumbs={[{ href: "/cards", label: t("title") }]} title={t("add")} />
      <NewCard defaultCurrency={user.preferences.currency} />
    </>
  );
}
