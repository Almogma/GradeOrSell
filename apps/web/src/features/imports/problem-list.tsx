"use client";

import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Panel } from "@/components/ui/panel";

type Problem = { line: number; reasons: string[]; description: string };

/** The rows of a file that are left out, each with the reasons. */
export function ProblemList({
  title,
  note,
  problems,
}: {
  title: string;
  note: ReactNode;
  problems: Problem[];
}) {
  const t = useTranslations("imports");
  if (problems.length === 0) return null;
  return (
    <Panel title={title} note={note} flush>
      <ul className="divide-y divide-line border-t border-line">
        {problems.map(({ line, reasons, description }) => (
          <li key={line} className="px-4 py-2">
            <p className="text-sm font-medium">
              {t("line", { line })}: {reasons.join(" ")}
            </p>
            <p className="text-sm wrap-anywhere text-muted">
              <bdi>{description}</bdi>
            </p>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
