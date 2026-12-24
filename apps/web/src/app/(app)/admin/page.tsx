import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";
import { requireUser } from "@/lib/api/server";
import { SystemView } from "./system-view";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("system"))("title") };
}

export default async function AdminPage() {
  if ((await requireUser()).role !== "admin") notFound();
  return <SystemView />;
}
