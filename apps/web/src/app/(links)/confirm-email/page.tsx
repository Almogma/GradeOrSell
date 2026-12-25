import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ConfirmForm } from "./confirm-form";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("links"))("confirmTitle") };
}

export default async function ConfirmEmailPage() {
  const t = await getTranslations("links");
  return (
    <>
      <h1 className="label-type mb-8 text-3xl">{t("confirmTitle")}</h1>
      <ConfirmForm />
    </>
  );
}
