"use client";

import { useTranslations } from "next-intl";
import { Button } from "./button";
import { Dialog } from "./dialog";
import { ErrorNotice } from "./notice";

type ConfirmProps = {
  open: boolean;
  onClose: () => void;
  title: string;
  body: string;
  action: string;
  onConfirm: () => void;
  busy: boolean;
  error: unknown;
};

/** Asks before something that cannot be undone. Starts on the safe answer. */
export function Confirm({
  open,
  onClose,
  title,
  body,
  action,
  onConfirm,
  busy,
  error,
}: ConfirmProps) {
  const t = useTranslations("common");
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => !next && onClose()}
      title={title}
      description={body}
    >
      <div className="grid gap-5">
        <ErrorNotice error={error} />
        <div className="flex flex-wrap justify-end gap-3">
          <Button variant="secondary" autoFocus onClick={onClose}>
            {t("cancel")}
          </Button>
          <Button variant="danger" busy={busy} onClick={onConfirm}>
            {action}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
