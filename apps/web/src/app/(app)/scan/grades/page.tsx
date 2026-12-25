import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { OutcomesView } from "@/features/scan/outcomes/outcomes-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("scan.outcomes"))("title") };
}

export default function GradesPage() {
  return <OutcomesView />;
}
