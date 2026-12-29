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
      <h1 className="mb-5 text-3xl font-semibold">{t("createAccount")}</h1>
      {options.registration_open ? <AuthForm mode="register" /> : <p>{t("registrationClosed")}</p>}
      <p className="mt-6 text-sm text-muted">
        {t("haveAccount")}{" "}
        <Link href="/login" className="font-medium text-action hover:underline">
          {t("signIn")}
        </Link>
      </p>
    </>
  );
}
