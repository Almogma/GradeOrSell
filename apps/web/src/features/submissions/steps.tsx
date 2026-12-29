import { Check } from "lucide-react";
import { useTranslations } from "next-intl";
import type { Tone } from "@/components/ui/badge";
import type { Submission } from "@/lib/api/client";
import { cn } from "@/lib/cn";
import { statuses } from "./submission-form";

export const statusTones: Record<Submission["status"], Tone> = {
  under_review: "neutral",
  ready: "accent",
  shipped: "warn",
  received: "warn",
  grading: "warn",
  completed: "good",
  returned: "good",
};

/** Where the cards are on their way there and back. */
export function Steps({ status }: { status: Submission["status"] }) {
  const t = useTranslations("submissions");
  const now = statuses.indexOf(status);
  return (
    <ol aria-label={t("progress")} className="grid grid-cols-7 gap-1 panel px-4 py-3">
      {statuses.map((name, index) => {
        const isDone = index < now || status === "returned";
        const isNow = index === now;
        return (
          <li
            key={name}
            aria-current={isNow ? "step" : undefined}
            className={cn("min-w-0 text-xs", isNow ? "font-medium" : "text-muted")}
          >
            <span
              aria-hidden="true"
              className={cn(
                "mb-1.5 block h-1 rounded-full",
                isDone || isNow ? "bg-fill" : "bg-raised",
              )}
            />
            <span className="flex items-center gap-1 max-md:sr-only">
              {isDone && <Check size={12} aria-hidden="true" className="shrink-0 text-action" />}
              <span className="truncate">{t(`status_${name}`)}</span>
            </span>
          </li>
        );
      })}
      <li aria-hidden="true" className="col-span-full text-sm font-medium md:hidden">
        {t(`status_${status}`)}
      </li>
    </ol>
  );
}
