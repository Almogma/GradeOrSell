import Link from "next/link";
import { useTranslations } from "next-intl";
import { Logo } from "@/components/logo";

export default function NotFound() {
  const t = useTranslations("common");
  return (
    <main className="mx-auto grid min-h-dvh max-w-md content-center gap-4 p-6">
      <Logo />
      <h1 className="font-semibold mt-6 text-3xl">{t("notFoundTitle")}</h1>
      <p className="text-muted">{t("notFoundBody")}</p>
      <Link href="/" className="font-semibold text-action underline underline-offset-4">
        {t("home")}
      </Link>
    </main>
  );
}
