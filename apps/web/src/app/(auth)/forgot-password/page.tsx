import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ForgotForm } from "./forgot-form";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("links"))("forgotTitle") };
}

export default async function ForgotPasswordPage() {
  const t = await getTranslations("links");
  return (
    <>
      <h1 className="font-semibold mb-4 text-3xl">{t("forgotTitle")}</h1>
      <ForgotForm />
    </>
  );
}
