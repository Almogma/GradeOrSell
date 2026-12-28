import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { GameView } from "@/features/games/game-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("games"))("title") };
}

export default async function GamePage({ params }: { params: Promise<{ slug: string }> }) {
  return <GameView slug={(await params).slug} />;
}
