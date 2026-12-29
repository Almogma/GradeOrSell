"use client";

import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";

export default function ErrorPage({ retry }: { retry: () => void }) {
  const t = useTranslations();
  return (
    <main className="mx-auto grid min-h-dvh max-w-md content-center justify-items-start gap-4 p-6">
      <h1 className="font-semibold text-3xl">{t("common.errorTitle")}</h1>
      <p className="text-muted">{t("errors.service_unavailable")}</p>
      <Button onClick={retry}>{t("common.retry")}</Button>
    </main>
  );
}
