"use client";

import { useQuery } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { useTranslations } from "next-intl";
import { ButtonLink } from "@/components/ui/button";
import { opportunities, priceChecks, usualCosts } from "@/features/advice/queries";
import { noFilters } from "@/features/advice/filters";
import type { Portfolio } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { stepsOf } from "./first-steps-rules";

const places = { cards: "/import", costs: "/price-checks", price: "/price-checks" } as const;

/** The way from an empty account to the first advice. Gone once there is one. */
export function FirstSteps({ portfolio }: { portfolio: Portfolio }) {
  const t = useTranslations("firstSteps");
  const costs = useQuery(usualCosts);
  const advice = useQuery(opportunities(noFilters));
  const checks = useQuery(priceChecks(null, 0));
  // Only what is known counts, so that a finished step does not look open for a moment.
  if (!costs.data || !advice.data || !checks.data) return null;
  const steps = stepsOf({
    copies: portfolio.copies,
    raw: portfolio.raw,
    hasCosts: costs.data.grading_fee !== null,
    advice: advice.data.counts,
    answered: checks.data.answered,
  });
  const current = steps.find((step) => !step.done);
  if (!current) return null;
  return (
    <section
      aria-labelledby="steps-title"
      className="mb-8 max-w-3xl rounded-xl border border-line bg-surface p-5"
    >
      <h2 id="steps-title" className="label-type text-xl">
        {t("title")}
      </h2>
      <ol className="mt-4 grid gap-4">
        {steps.map((step, index) => (
          <li key={step.name} className="flex gap-3">
            <span
              className={cn(
                "grid size-7 shrink-0 place-items-center rounded-full text-sm font-semibold",
                step.done ? "bg-raised text-good" : "border border-control",
              )}
            >
              {step.done ? <Check size={16} aria-hidden="true" /> : index + 1}
            </span>
            <div className="min-w-0 flex-1">
              <h3 className={cn("font-semibold", step.done && "text-muted")}>
                {t(step.name)}
                {step.done && <span className="sr-only"> ({t("done")})</span>}
              </h3>
              {step === current && (
                <>
                  <p className="mt-1 text-sm text-muted">{t(`${step.name}Why`)}</p>
                  <div className="mt-3 flex flex-wrap gap-3">
                    <ButtonLink href={places[step.name]}>{t(`${step.name}Go`)}</ButtonLink>
                    {step.name === "cards" && portfolio.copies === 0 && (
                      <ButtonLink href="/cards/new" variant="secondary">
                        {t("cardsByHand")}
                      </ButtonLink>
                    )}
                  </div>
                </>
              )}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
