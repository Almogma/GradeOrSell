import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { authOptions } from "@/lib/api/server";
import { AuthForm } from "../auth-form";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("auth"))("createAccount") };
}

export default async function RegisterPage() {
  const [t, options] = await Promise.all([getTranslations("auth"), authOptions()]);
  return (
    <>
      <h1 className="font-semibold mb-4 text-3xl">{t("createAccount")}</h1>
      {options.registration_open ? <AuthForm mode="register" /> : <p>{t("registrationClosed")}</p>}
      <p className="mt-8 text-sm text-muted">
        {t("haveAccount")}{" "}
        <Link href="/login" className="font-semibold text-action underline underline-offset-4">
          {t("signIn")}
        </Link>
      </p>
    </>
  );
}
