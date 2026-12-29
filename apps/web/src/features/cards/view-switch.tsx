"use client";

import { LayoutGrid, Rows3 } from "lucide-react";
import { useTranslations } from "next-intl";
import { Segmented } from "@/components/ui/segmented";
import type { View } from "./filters";

/** Rows or pictures. */
export function ViewSwitch({ view, onChange }: { view: View; onChange: (view: View) => void }) {
  const t = useTranslations("cards");
  return (
    <Segmented
      label={t("view")}
      value={view}
      onChange={onChange}
      options={[
        { value: "list", label: <Rows3 size={16} />, title: t("view_list") },
        { value: "grid", label: <LayoutGrid size={16} />, title: t("view_grid") },
      ]}
    />
  );
}
