import { useTranslations } from "next-intl";
import { Logo } from "@/components/logo";
import { ButtonLink } from "@/components/ui/button";

export default function NotFound() {
  const t = useTranslations("common");
  return (
    <main className="mx-auto grid min-h-dvh max-w-md content-center justify-items-start gap-3 p-6">
      <Logo />
      <h1 className="mt-4 text-3xl font-semibold">{t("notFoundTitle")}</h1>
      <p className="text-muted">{t("notFoundBody")}</p>
      <ButtonLink href="/">{t("home")}</ButtonLink>
    </main>
  );
}
