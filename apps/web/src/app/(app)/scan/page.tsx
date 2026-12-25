import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ScanView } from "@/features/scan/scan-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("scan"))("title") };
}

const ID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;

export default async function ScanPage({
  searchParams,
}: {
  searchParams: Promise<{ card?: string | string[] }>;
}) {
  const { card } = await searchParams;
  return <ScanView initialCard={typeof card === "string" && ID.test(card) ? card : null} />;
}
