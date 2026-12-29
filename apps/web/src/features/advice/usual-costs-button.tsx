"use client";

import { useQuery } from "@tanstack/react-query";
import { SlidersHorizontal } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { CostsForm } from "./costs-form";
import { usualCosts } from "./queries";

/** The costs that count for every card, and a place to change them. */
export function UsualCostsButton() {
  const t = useTranslations("advice");
  const costs = useQuery(usualCosts);
  const [editing, setEditing] = useState(false);
  if (!costs.data) return null;
  return (
    <>
      <Button variant="secondary" onClick={() => setEditing(true)}>
        <SlidersHorizontal size={18} aria-hidden="true" />
        {t("costs")}
      </Button>
      <Dialog open={editing} onOpenChange={setEditing} title={t("costs")}>
        <CostsForm costs={costs.data} onDone={() => setEditing(false)} />
      </Dialog>
    </>
  );
}
