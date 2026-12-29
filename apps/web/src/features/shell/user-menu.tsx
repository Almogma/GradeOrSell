"use client";

import { useMutation } from "@tanstack/react-query";
import { LogOut, Monitor, Moon, Settings, Sun } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import { Menu, MenuChoice, MenuItem, MenuLine } from "@/components/ui/menu";
import { ErrorNotice } from "@/components/ui/notice";
import { forgetThisBrowser } from "@/features/messages/browser-push";
import type { Theme } from "@/i18n/config";
import { api, unwrap, type Preferences } from "@/lib/api/client";
import { rememberDisplay } from "@/lib/display-cookies";

/** Who is signed in, how the application looks, and the way out. */
export function UserMenu({ name, preferences }: { name: string; preferences: Preferences }) {
  const t = useTranslations();
  const [theme, setTheme] = useState<Theme>(preferences.theme);
  const save = useMutation({
    mutationFn: (next: Theme) =>
      unwrap(api.PATCH("/api/v1/me/preferences", { body: { ...preferences, theme: next } })),
  });
  const choose = (next: Theme) => {
    setTheme(next);
    rememberDisplay({ theme: next });
    document.documentElement.dataset.theme = next;
    save.mutate(next);
  };
  const signOut = useMutation({
    mutationFn: async () => {
      await forgetThisBrowser();
      await unwrap(api.POST("/api/v1/auth/logout"));
    },
    // A full load, so no private data stays in memory.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    onSuccess: () => window.location.assign("/login"),
  });
  return (
    <>
      <Menu
        trigger={
          <button
            type="button"
            aria-label={t("nav.account", { name })}
            className="grid size-control place-items-center rounded-md hover:bg-raised"
          >
            <span
              aria-hidden="true"
              className="grid size-7 place-items-center rounded-full bg-action-soft text-xs font-semibold text-action uppercase"
            >
              {[...name][0]}
            </span>
          </button>
        }
      >
        <p className="truncate px-2.5 pt-1.5 pb-2 text-sm font-medium">
          <bdi>{name}</bdi>
        </p>
        <MenuLine />
        <MenuChoice
          label={t("settings.theme")}
          value={theme}
          onChange={choose}
          options={[
            { value: "system", label: t("settings.themeSystem"), icon: <Monitor size={16} /> },
            { value: "light", label: t("settings.themeLight"), icon: <Sun size={16} /> },
            { value: "dark", label: t("settings.themeDark"), icon: <Moon size={16} /> },
          ]}
        />
        <MenuLine />
        <MenuItem asChild>
          <Link href="/settings">
            <Settings size={16} aria-hidden="true" />
            {t("nav.settings")}
          </Link>
        </MenuItem>
        <MenuItem onSelect={() => signOut.mutate()}>
          <LogOut size={16} aria-hidden="true" className="rtl:-scale-x-100" />
          {t("nav.signOut")}
        </MenuItem>
      </Menu>
      <div className="fixed end-4 top-16 z-30 max-w-xs empty:hidden">
        <ErrorNotice error={signOut.error ?? save.error} />
      </div>
    </>
  );
}
