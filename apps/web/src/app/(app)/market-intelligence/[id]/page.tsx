import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { EvidenceView } from "@/features/intelligence/evidence-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("intelligence"))("evidence") };
}

export default async function EvidencePage({ params }: { params: Promise<{ id: string }> }) {
  return <EvidenceView id={(await params).id} />;
}
