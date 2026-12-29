"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorNotice, Skeleton } from "@/components/ui/notice";
import { Status } from "@/components/ui/status";
import { api, unwrap } from "@/lib/api/client";
import { CodeField, PasswordField, read } from "./fields";
import { twoFactorKey, useTwoFactor } from "./queries";
import { RecoveryCodes } from "./recovery-codes";
import { Setup } from "./setup";

type Open = "setup" | "newCodes" | "turnOff";

export function TwoFactor() {
  const t = useTranslations("twoFactor");
  const state = useTwoFactor();
  const [open, setOpen] = useState<Open | null>(null);
  const close = () => setOpen(null);

  if (state.isPending) return <Skeleton className="h-24" />;
  if (state.isError)
    return <ErrorNotice error={state.error} onRetry={() => void state.refetch()} />;
  return (
    <div className="grid gap-3">
      <Status state={state.data.is_on ? "good" : "off"}>
        {t(state.data.is_on ? "on" : "off")}
      </Status>
      <p className="text-sm text-muted">
        {state.data.is_on ? t("codesLeft", { count: state.data.recovery_codes_left }) : t("why")}
      </p>
      <div className="flex flex-wrap gap-3">
        {state.data.is_on ? (
          <>
            <Button variant="secondary" onClick={() => setOpen("newCodes")}>
              {t("newCodes")}
            </Button>
            <Button variant="danger" onClick={() => setOpen("turnOff")}>
              {t("turnOff")}
            </Button>
          </>
        ) : (
          <Button variant="secondary" onClick={() => setOpen("setup")}>
            {t("setUp")}
          </Button>
        )}
      </div>
      <Dialog
        open={open !== null}
        onOpenChange={(next) => !next && close()}
        title={t(open ?? "setup")}
      >
        {open === "setup" && <Setup onDone={close} />}
        {open === "newCodes" && <NewCodes onDone={close} />}
        {open === "turnOff" && <TurnOff onDone={close} />}
      </Dialog>
    </div>
  );
}

type Proof = { password: string; code: string };

function useRefresh() {
  const client = useQueryClient();
  return () => client.invalidateQueries({ queryKey: twoFactorKey });
}

function NewCodes({ onDone }: { onDone: () => void }) {
  const t = useTranslations("twoFactor");
  const renew = useMutation({
    mutationFn: (body: Proof) => unwrap(api.POST("/api/v1/me/two-factor/recovery-codes", { body })),
    onSuccess: useRefresh(),
  });
  if (renew.data) return <RecoveryCodes codes={renew.data.recovery_codes} onDone={onDone} />;
  return (
    <ProofForm
      body={t("newCodesBody")}
      action={t("newCodes")}
      onProof={renew.mutate}
      busy={renew.isPending}
      error={renew.error}
    />
  );
}

function TurnOff({ onDone }: { onDone: () => void }) {
  const t = useTranslations("twoFactor");
  const refresh = useRefresh();
  const turnOff = useMutation({
    mutationFn: (body: Proof) => unwrap(api.POST("/api/v1/me/two-factor/turn-off", { body })),
    onSuccess: async () => {
      await refresh();
      onDone();
    },
  });
  return (
    <ProofForm
      body={t("turnOffBody")}
      action={t("turnOff")}
      onProof={turnOff.mutate}
      busy={turnOff.isPending}
      error={turnOff.error}
      dangerous
    />
  );
}

/** Asks for the password and a code again, because an open screen proves neither. */
function ProofForm({
  body,
  action,
  onProof,
  busy,
  error,
  dangerous = false,
}: {
  body: string;
  action: string;
  onProof: (proof: Proof) => void;
  busy: boolean;
  error: unknown;
  dangerous?: boolean;
}) {
  const t = useTranslations("twoFactor");
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    onProof({ password: read(form, "password"), code: read(form, "code") });
  };
  return (
    <form onSubmit={onSubmit} className="grid gap-5">
      <p>{body}</p>
      <PasswordField />
      <CodeField label={t("code")} hint={t("codeHint")} />
      <ErrorNotice error={error} />
      <Button type="submit" variant={dangerous ? "danger" : "primary"} busy={busy}>
        {action}
      </Button>
    </form>
  );
}
