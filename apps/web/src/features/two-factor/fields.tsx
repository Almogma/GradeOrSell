"use client";

import { useTranslations } from "next-intl";
import { TextField } from "@/components/ui/field";

export function read(form: HTMLFormElement, name: string): string {
  return String(new FormData(form).get(name) ?? "");
}

export function PasswordField() {
  const t = useTranslations("twoFactor");
  return (
    <TextField
      label={t("password")}
      name="password"
      type="password"
      dir="ltr"
      autoComplete="current-password"
      maxLength={128}
      required
    />
  );
}

/** Takes letters too, because a recovery code can stand in for the app. */
export function CodeField({
  label,
  hint,
  autoFocus,
}: {
  label: string;
  hint?: string;
  autoFocus?: boolean;
}) {
  return (
    <TextField
      label={label}
      hint={hint}
      name="code"
      dir="ltr"
      autoComplete="one-time-code"
      autoCapitalize="characters"
      spellCheck={false}
      minLength={6}
      maxLength={40}
      required
      autoFocus={autoFocus}
    />
  );
}
