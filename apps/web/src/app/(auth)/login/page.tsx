import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { authOptions } from "@/lib/api/server";
import { AuthForm } from "../auth-form";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("auth"))("signIn") };
}

export default async function LoginPage() {
  const [t, options] = await Promise.all([getTranslations(), authOptions()]);
  return (
    <>
      <h1 className="font-semibold mb-4 text-3xl">{t("auth.signIn")}</h1>
      <AuthForm mode="login" />
      {options.password_links && (
        <p className="mt-5 text-sm">
          <Link href="/forgot-password" className="text-action underline underline-offset-4">
            {t("links.forgot")}
          </Link>
        </p>
      )}
      {options.registration_open && (
        <p className="mt-8 text-sm text-muted">
          {t("auth.noAccount")}{" "}
          <Link href="/register" className="font-semibold text-action underline underline-offset-4">
            {t("auth.createAccount")}
          </Link>
        </p>
      )}
    </>
  );
}
