"use client";

import { useMutation } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { CodeField, PasswordField, read } from "@/features/two-factor/fields";
import { useTwoFactor } from "@/features/two-factor/queries";
import { api, unwrap } from "@/lib/api/client";

export function OwnData() {
  const t = useTranslations("ownData");
  const [deleting, setDeleting] = useState(false);
  return (
    <div className="grid gap-5">
      <div className="grid justify-items-start gap-2.5">
        <p className="text-sm text-muted">{t("downloadBody")}</p>
        <a
          href="/api/v1/me/data"
          download
          className="inline-flex min-h-control items-center gap-2 rounded-md border border-control/70 bg-surface px-3.5 text-sm font-medium hover:border-control hover:bg-raised"
        >
          <Download size={16} aria-hidden="true" />
          {t("download")}
        </a>
      </div>
      <div className="grid justify-items-start gap-2.5">
        <p className="text-sm text-muted">{t("deleteBody")}</p>
        <Button variant="danger" onClick={() => setDeleting(true)}>
          {t("delete")}
        </Button>
      </div>
      <Dialog
        open={deleting}
        onOpenChange={setDeleting}
        title={t("delete")}
        description={t("deleteWarning")}
      >
        <DeleteForm />
      </Dialog>
    </div>
  );
}

function DeleteForm() {
  const t = useTranslations();
  const twoFactor = useTwoFactor();
  const remove = useMutation({
    mutationFn: (body: { password: string; code?: string }) =>
      unwrap(api.POST("/api/v1/me/delete", { body })),
    // A full load, so no private data stays in memory.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    onSuccess: () => window.location.assign("/login"),
  });
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    remove.mutate({
      password: read(form, "password"),
      code: read(form, "code") || undefined,
    });
  };

  if (twoFactor.isPending) return <Skeleton className="h-24" />;
  if (twoFactor.isError)
    return <ErrorNotice error={twoFactor.error} onRetry={() => void twoFactor.refetch()} />;
  return (
    <form onSubmit={onSubmit} className="grid gap-5">
      <PasswordField />
      {twoFactor.data.is_on && (
        <CodeField label={t("twoFactor.code")} hint={t("twoFactor.codeHint")} />
      )}
      <ErrorNotice error={remove.error} />
      <Button type="submit" variant="danger" busy={remove.isPending || remove.isSuccess}>
        {t("ownData.deleteForever")}
      </Button>
    </form>
  );
}
