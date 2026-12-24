import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { registrationOpen } from "@/lib/api/server";
import { AuthForm } from "../auth-form";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("auth"))("signIn") };
}

export default async function LoginPage() {
  const t = await getTranslations("auth");
  return (
    <>
      <h1 className="label-type mb-8 text-3xl">{t("signIn")}</h1>
      <AuthForm mode="login" />
      {(await registrationOpen()) && (
        <p className="mt-8 text-sm text-muted">
          {t("noAccount")}{" "}
          <Link href="/register" className="font-semibold text-action underline underline-offset-4">
            {t("createAccount")}
          </Link>
        </p>
      )}
    </>
  );
}
