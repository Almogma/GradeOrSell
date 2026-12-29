"use client";

import { useTranslations } from "next-intl";
import { Meter } from "@/components/ui/meter";
import type { Advice } from "@/lib/api/client";

const dimensions = ["profitability", "market", "condition", "data_quality"] as const;

/** The parts of the score, and the reasons that had no room above. */
export function Scores({ advice, rest }: { advice: Advice; rest: string[] }) {
  const t = useTranslations("advice");
  return (
    <details className="text-sm">
      <summary className="min-h-8 content-center font-medium pointer-coarse:min-h-control">
        {advice.score === null ? t("scores") : t("scoresWith", { score: advice.score })}
      </summary>
      <dl className="grid gap-2">
        {dimensions.map((name) => {
          const value = advice.scores[name];
          return (
            <div key={name}>
              <div className="flex justify-between gap-4">
                <dt className="text-muted">{t(`score_${name}`)}</dt>
                <dd>{value === null ? t("unknown") : t("outOf", { value })}</dd>
              </div>
              <Meter share={(value ?? 0) / 100} className="mt-1" />
            </div>
          );
        })}
      </dl>
      {rest.length > 0 && (
        <ul className="mt-3 grid list-disc gap-1 ps-4">
          {rest.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}
      <p className="mt-2 pb-2 text-xs text-muted">{t("scoresNote")}</p>
    </details>
  );
}
