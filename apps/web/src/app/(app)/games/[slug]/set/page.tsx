import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ChecklistView } from "@/features/games/checklist-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("games"))("checklist") };
}

export default async function SetPage({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { language, name } = await searchParams;
  return (
    <ChecklistView
      game={(await params).slug}
      language={String(language ?? "en")}
      name={String(name ?? "")}
    />
  );
}
