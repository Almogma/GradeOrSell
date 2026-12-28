import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { CollectionsView } from "./collections-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("collections"))("overview") };
}

export default function CollectionsPage() {
  return <CollectionsView />;
}
