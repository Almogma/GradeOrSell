import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { AssistantView } from "@/features/assistant/assistant-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("assistant"))("title") };
}

export default function AssistantPage() {
  return <AssistantView />;
}
