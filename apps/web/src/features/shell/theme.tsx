"use client";

import { useMutation } from "@tanstack/react-query";
import { Moon, Sun } from "lucide-react";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState, useSyncExternalStore } from "react";
import { Button } from "@/components/ui/button";
import type { Theme } from "@/i18n/config";
import { api, unwrap, type Preferences } from "@/lib/api/client";
import { rememberDisplay } from "@/lib/display-cookies";

/** How the application looks. A change shows at once and is kept for the next visit. */
export function useTheme(preferences: Preferences) {
  const router = useRouter();
  const [theme, setTheme] = useState<Theme>(preferences.theme);
  const [saved, setSaved] = useState(preferences.theme);
  if (saved !== preferences.theme) {
    // It was changed in the settings.
    setSaved(preferences.theme);
    setTheme(preferences.theme);
  }
  const save = useMutation({
    mutationFn: (next: Theme) =>
      unwrap(api.PATCH("/api/v1/me/preferences", { body: { ...preferences, theme: next } })),
    onSuccess: () => router.refresh(),
  });
  const choose = (next: Theme) => {
    setTheme(next);
    rememberDisplay({ theme: next });
    document.documentElement.dataset.theme = next;
    save.mutate(next);
  };
  return { theme, choose, error: save.error };
}

const darkDevice = "(prefers-color-scheme: dark)";
const watchDevice = (onChange: () => void) => {
  const query = window.matchMedia(darkDevice);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
};

/** From light to dark and back, in one tap. Following the device is a choice in the menu. */
export function ThemeButton({
  theme,
  onChange,
}: {
  theme: Theme;
  onChange: (theme: Theme) => void;
}) {
  const t = useTranslations("nav");
  const isDeviceDark = useSyncExternalStore(
    watchDevice,
    () => window.matchMedia(darkDevice).matches,
    () => false,
  );
  const isDark = theme === "dark" || (theme === "system" && isDeviceDark);
  const Icon = isDark ? Sun : Moon;
  const label = t(isDark ? "toLight" : "toDark");
  return (
    <Button
      variant="quiet"
      size="icon"
      aria-label={label}
      title={label}
      onClick={() => onChange(isDark ? "light" : "dark")}
    >
      <Icon size={18} strokeWidth={1.75} aria-hidden="true" />
    </Button>
  );
}
