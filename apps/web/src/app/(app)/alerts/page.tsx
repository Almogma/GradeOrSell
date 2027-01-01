import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { AlertsView } from "@/features/alerts/alerts-view";
import { fromAddress } from "@/features/alerts/groups";
import { requireUser } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("alerts"))("title") };
}

export default async function AlertsPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const initial = fromAddress(await searchParams);
  return (
    <AlertsView
      // A link to another group, such as the bell, starts again.
      key={`${initial.group} ${initial.kind}`}
      isAdmin={(await requireUser()).role === "admin"}
      initial={initial}
    />
  );
}
