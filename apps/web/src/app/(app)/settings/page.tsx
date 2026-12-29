import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import type { ReactNode } from "react";
import { PageHeader } from "@/components/ui/page-header";
import { Devices } from "@/features/devices/devices";
import { MessagesSettings } from "@/features/messages/messages-settings";
import { OwnData } from "@/features/own-data/own-data";
import { Usage } from "@/features/plans/usage";
import { TwoFactor } from "@/features/two-factor/two-factor";
import { requireUser } from "@/lib/api/server";
import { DisplayForm, PasswordForm } from "./forms";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("settings"))("title") };
}

export default async function SettingsPage() {
  const [user, t] = await Promise.all([requireUser(), getTranslations("settings")]);
  const sections: { id: string; name: string; note: string; content: ReactNode }[] = [
    {
      id: "display",
      name: t("display"),
      note: t("displayNote"),
      content: (
        <DisplayForm
          preferences={user.preferences}
          timeZones={Intl.supportedValuesOf("timeZone")}
        />
      ),
    },
    {
      id: "messages",
      name: t("messages"),
      note: t("messagesNote"),
      content: <MessagesSettings email={user.email} />,
    },
    {
      id: "security",
      name: t("security"),
      note: t("securityNote"),
      content: <PasswordForm email={user.email} />,
    },
    {
      id: "two-factor",
      name: t("twoFactor"),
      note: t("twoFactorNote"),
      content: <TwoFactor />,
    },
    { id: "devices", name: t("devices"), note: t("devicesNote"), content: <Devices /> },
    { id: "usage", name: t("usage"), note: t("usageNote"), content: <Usage /> },
    { id: "own-data", name: t("ownData"), note: t("ownDataNote"), content: <OwnData /> },
  ];
  return (
    <>
      <PageHeader title={t("title")} />
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 xl:grid-cols-[11rem_minmax(0,58rem)]">
        <nav aria-label={t("sections")} className="sticky top-18 max-xl:hidden">
          <ul className="grid gap-0.5 text-sm">
            {sections.map(({ id, name }) => (
              <li key={id}>
                <a
                  href={`#${id}`}
                  className="block rounded-md px-2.5 py-1.5 text-muted hover:bg-raised hover:text-ink"
                >
                  {name}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <div className="grid gap-4">
          {sections.map(({ id, name, note, content }) => (
            <section
              key={id}
              aria-labelledby={id}
              className="grid gap-x-8 gap-y-4 panel p-4 md:grid-cols-[14rem_minmax(0,1fr)] md:p-5"
            >
              <div>
                <h2 id={id} className="scroll-mt-20 text-lg font-semibold">
                  {name}
                </h2>
                <p className="mt-0.5 text-sm text-muted">{note}</p>
              </div>
              <div className="min-w-0">{content}</div>
            </section>
          ))}
        </div>
      </div>
    </>
  );
}
