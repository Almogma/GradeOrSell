import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { registrationOpen } from "@/lib/api/server";
import { AuthForm } from "../auth-form";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("auth"))("createAccount") };
}

export default async function RegisterPage() {
  const t = await getTranslations("auth");
  return (
    <>
      <h1 className="label-type mb-8 text-3xl">{t("createAccount")}</h1>
      {(await registrationOpen()) ? <AuthForm mode="register" /> : <p>{t("registrationClosed")}</p>}
      <p className="mt-8 text-sm text-muted">
        {t("haveAccount")}{" "}
        <Link href="/login" className="font-semibold text-action underline underline-offset-4">
          {t("signIn")}
        </Link>
      </p>
    </>
  );
}
