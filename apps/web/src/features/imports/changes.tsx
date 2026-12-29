"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { Panel } from "@/components/ui/panel";
import type { ImportPlan, ImportReview } from "@/lib/api/client";
import { differences, type CopyValues } from "./differences";

type Updates = NonNullable<ImportPlan["updates"]>;

const FEW = 10;

/** What a file that was exported here says about the cards it came from. */
export function Changes({
  review: { plan, report, changes },
  busy,
  onChange,
}: {
  review: ImportReview;
  busy: boolean;
  onChange: (next: Partial<ImportPlan>) => void;
}) {
  const t = useTranslations("imports");
  const [isOpen, setOpen] = useState(false);
  const shown = isOpen ? changes : changes.slice(0, FEW);
  return (
    <Panel title={t("changes")} flush>
      <div className="grid gap-3 px-4 pb-4 text-sm">
        <div className="max-w-md">
          <SelectField
            label={t("updates")}
            hint={t("updatesHint")}
            value={plan.updates}
            disabled={busy}
            onChange={(event) => onChange({ updates: event.target.value as Updates })}
          >
            <option value="fill">{t("updatesFill")}</option>
            <option value="replace">{t("updatesReplace")}</option>
            <option value="none">{t("updatesNone")}</option>
          </SelectField>
        </div>
        {report.differ > 0 && <p>{t("differ", { count: report.differ })}</p>}
        {report.other_card > 0 && <p>{t("otherCard", { count: report.other_card })}</p>}
        {report.changed === 0 && <p className="text-muted">{t("noChanges")}</p>}
      </div>
      {shown.length > 0 && (
        <ul className="divide-y divide-line border-t border-line">
          {shown.map((row) => (
            <li key={row.line} className="grid gap-x-4 gap-y-1 px-4 py-2 sm:grid-cols-2">
              <span className="min-w-0 wrap-anywhere">
                <bdi className="block text-sm font-medium">{row.name}</bdi>
                <bdi className="text-xs text-muted">
                  {[row.number, row.set_name].filter(Boolean).join(" · ")}
                </bdi>
              </span>
              <Differences before={row.before} after={row.after} />
            </li>
          ))}
        </ul>
      )}
      {changes.length > FEW && !isOpen && (
        <div className="border-t border-line p-3">
          <Button variant="secondary" onClick={() => setOpen(true)}>
            {t("showChanges", { count: changes.length })}
          </Button>
        </div>
      )}
      {isOpen && report.changed > changes.length && (
        <p className="border-t border-line p-4 text-sm text-muted">
          {t("moreChanges", { count: report.changed - changes.length })}
        </p>
      )}
    </Panel>
  );
}

function Differences({ before, after }: { before: CopyValues; after: CopyValues }) {
  const t = useTranslations();
  const format = useFormatter();
  const text = (values: CopyValues, name: ReturnType<typeof differences>[number]["name"]) => {
    const value = values[name];
    if (!value) return "";
    if (name === "condition") return t(`conditions.${value as "near_mint"}`);
    if ((name === "price" || name === "expenses") && values.currency)
      return format.number(Number(value), { style: "currency", currency: values.currency });
    return value;
  };
  return (
    <dl className="grid content-start gap-1 text-sm">
      {differences(before, after).map(({ name, isReplaced }) => (
        <div key={name} className="flex min-w-0 flex-wrap gap-x-2">
          <dt className="text-muted">{t(`importFields.${name}`)}</dt>
          <dd className="min-w-0 wrap-anywhere">
            <bdi className="font-medium">{text(after, name)}</bdi>
            {isReplaced && (
              <>
                {" "}
                {t("imports.insteadOf")} <bdi>{text(before, name)}</bdi>
              </>
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}
