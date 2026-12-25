"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";

export function RecoveryCodes({ codes, onDone }: { codes: string[]; onDone: () => void }) {
  const t = useTranslations("twoFactor");
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    // Refused without permission. The codes stay on the screen to be written down.
    const worked = await navigator.clipboard?.writeText(codes.join("\n")).then(
      () => true,
      () => false,
    );
    setCopied(worked ?? false);
  };
  return (
    <div className="grid gap-5">
      <p>{t("recoveryBody")}</p>
      <ul
        dir="ltr"
        aria-label={t("recoveryCodes")}
        className="grid gap-x-6 gap-y-1 rounded-md border border-line bg-raised p-4 font-mono text-sm sm:grid-cols-2"
      >
        {codes.map((code) => (
          <li key={code}>{code}</li>
        ))}
      </ul>
      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={onDone}>{t("saved")}</Button>
        <Button variant="secondary" onClick={() => void copy()}>
          {t("copy")}
        </Button>
        <p role="status" className="text-sm font-semibold text-good">
          {copied ? t("copied") : ""}
        </p>
      </div>
    </div>
  );
}
