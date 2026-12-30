import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { WatchlistView } from "@/features/watchlist/watchlist-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("watchlist"))("title") };
}

export default function WatchlistPage() {
  return <WatchlistView />;
}
