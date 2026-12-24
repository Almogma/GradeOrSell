import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ImportView } from "@/features/imports/import-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("imports"))("title") };
}

export default async function ImportJobPage({ params }: { params: Promise<{ id: string }> }) {
  return <ImportView id={(await params).id} />;
}
