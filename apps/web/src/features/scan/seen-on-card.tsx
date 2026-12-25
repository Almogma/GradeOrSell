"use client";

import { useTranslations } from "next-intl";
import type { Assessment } from "@/lib/api/client";

/** What the owner saw on the card itself. */
export function SeenOnCard({ assessment }: { assessment: Assessment }) {
  const t = useTranslations("scan");
  return (
    <dl className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-sm">
      {(["corners", "edges", "surface"] as const).map((name) => (
        <div key={name} className="flex gap-1.5">
          <dt className="text-muted">{t(`attributes.${name}`)}:</dt>
          <dd className="font-semibold">{t(`observations.${assessment[name] ?? "none"}`)}</dd>
        </div>
      ))}
    </dl>
  );
}
