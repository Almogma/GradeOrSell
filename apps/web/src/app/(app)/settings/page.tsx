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
      <h1 className="label-type mb-8 text-3xl">{t("title")}</h1>
      <section aria-labelledby="display" className="border-t border-line py-8">
        <h2 id="display" className="label-type mb-6 text-xl">
          {t("display")}
        </h2>
        <DisplayForm
          preferences={user.preferences}
          timeZones={Intl.supportedValuesOf("timeZone")}
        />
      </section>
      <section aria-labelledby="messages" className="border-t border-line py-8">
        <h2 id="messages" className="label-type mb-6 text-xl">
          {t("messages")}
        </h2>
        <MessagesSettings email={user.email} />
      </section>
      <section aria-labelledby="security" className="border-t border-line py-8">
        <h2 id="security" className="label-type mb-6 text-xl">
          {t("security")}
        </h2>
        <PasswordForm email={user.email} />
      </section>
      <section aria-labelledby="two-factor" className="border-t border-line py-8">
        <h2 id="two-factor" className="label-type mb-6 text-xl">
          {t("twoFactor")}
        </h2>
        <TwoFactor />
      </section>
      <section aria-labelledby="devices" className="border-t border-line py-8">
        <h2 id="devices" className="label-type mb-6 text-xl">
          {t("devices")}
        </h2>
        <Devices />
      </section>
      <section aria-labelledby="usage" className="border-t border-line py-8">
        <h2 id="usage" className="label-type mb-6 text-xl">
          {t("usage")}
        </h2>
        <Usage />
      </section>
      <section aria-labelledby="own-data" className="border-t border-line py-8">
        <h2 id="own-data" className="label-type mb-6 text-xl">
          {t("ownData")}
        </h2>
        <OwnData />
      </section>
    </div>
  );
}
