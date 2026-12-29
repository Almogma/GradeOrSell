import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ResetForm } from "./reset-form";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("links"))("resetTitle") };
}

export default async function ResetPasswordPage() {
  const t = await getTranslations("links");
  return (
    <>
      <h1 className="mb-5 text-3xl font-semibold">{t("resetTitle")}</h1>
      <ResetForm />
    </>
  );
}
