import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { Devices } from "@/features/devices/devices";
import { MessagesSettings } from "@/features/messages/messages-settings";
import { OwnData } from "@/features/own-data/own-data";
import { TwoFactor } from "@/features/two-factor/two-factor";
import { Usage } from "@/features/plans/usage";
import { requireUser } from "@/lib/api/server";
import { DisplayForm, PasswordForm } from "./forms";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("settings"))("title") };
}

export default async function SettingsPage() {
  const [user, t] = await Promise.all([requireUser(), getTranslations("settings")]);
  return (
    <div className="max-w-xl">
      <h1 className="font-semibold mb-4 text-3xl">{t("title")}</h1>
      <section aria-labelledby="display" className="border-t border-line py-8">
        <h2 id="display" className="font-semibold mb-3 text-lg">
          {t("display")}
        </h2>
        <DisplayForm
          preferences={user.preferences}
          timeZones={Intl.supportedValuesOf("timeZone")}
        />
      </section>
      <section aria-labelledby="messages" className="border-t border-line py-8">
        <h2 id="messages" className="font-semibold mb-3 text-lg">
          {t("messages")}
        </h2>
        <MessagesSettings email={user.email} />
      </section>
      <section aria-labelledby="security" className="border-t border-line py-8">
        <h2 id="security" className="font-semibold mb-3 text-lg">
          {t("security")}
        </h2>
        <PasswordForm email={user.email} />
      </section>
      <section aria-labelledby="two-factor" className="border-t border-line py-8">
        <h2 id="two-factor" className="font-semibold mb-3 text-lg">
          {t("twoFactor")}
        </h2>
        <TwoFactor />
      </section>
      <section aria-labelledby="devices" className="border-t border-line py-8">
        <h2 id="devices" className="font-semibold mb-3 text-lg">
          {t("devices")}
        </h2>
        <Devices />
      </section>
      <section aria-labelledby="usage" className="border-t border-line py-8">
        <h2 id="usage" className="font-semibold mb-3 text-lg">
          {t("usage")}
        </h2>
        <Usage />
      </section>
      <section aria-labelledby="own-data" className="border-t border-line py-8">
        <h2 id="own-data" className="font-semibold mb-3 text-lg">
          {t("ownData")}
        </h2>
        <OwnData />
      </section>
    </div>
  );
}
