import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { SubmissionDetails } from "@/features/submissions/submission-details";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("submissions"))("submission") };
}

export default async function SubmissionPage({ params }: { params: Promise<{ id: string }> }) {
  return <SubmissionDetails id={(await params).id} />;
}
