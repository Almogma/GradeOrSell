import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ConversationView } from "@/features/assistant/conversation-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("assistant"))("title") };
}

export default async function ConversationPage({ params }: { params: Promise<{ id: string }> }) {
  return <ConversationView id={(await params).id} />;
}
