import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ScanView } from "@/features/scan/scan-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("scan"))("title") };
}

export default function ScanPage() {
  return <ScanView />;
}
