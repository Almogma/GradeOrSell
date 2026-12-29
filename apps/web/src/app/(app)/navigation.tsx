"use client";

import { useMutation } from "@tanstack/react-query";
import {
  Activity,
  GalleryVerticalEnd,
  LayoutDashboard,
  LogOut,
  MessagesSquare,
  PackageCheck,
  Scale,
  ScanLine,
  SlidersHorizontal,
} from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Logo } from "@/components/logo";
import { ErrorNotice } from "@/components/ui/notice";
import { AlertsLink } from "@/features/alerts/alerts-link";
import { forgetThisBrowser } from "@/features/messages/browser-push";
import { api, unwrap } from "@/lib/api/client";
import { cn } from "@/lib/cn";

// The bottom bar of a phone has no room for those that are on top.
const pages = [
  { href: "/", label: "overview", icon: LayoutDashboard, adminOnly: false, onTop: false },
  { href: "/cards", label: "cards", icon: GalleryVerticalEnd, adminOnly: false, onTop: false },
  { href: "/opportunities", label: "advice", icon: Scale, adminOnly: false, onTop: false },
  {
    href: "/submissions",
    label: "submissions",
    icon: PackageCheck,
    adminOnly: false,
    onTop: false,
  },
  { href: "/scan", label: "scan", icon: ScanLine, adminOnly: false, onTop: false },
  { href: "/settings", label: "settings", icon: SlidersHorizontal, adminOnly: false, onTop: false },
  { href: "/assistant", label: "assistant", icon: MessagesSquare, adminOnly: false, onTop: true },
  { href: "/admin", label: "system", icon: Activity, adminOnly: true, onTop: true },
] as const;

/**
 * A sidebar on wide screens. On phones a bottom bar within reach of a thumb, with what is
 * rarely needed at the top instead.
 */
export function Navigation({ name, isAdmin }: { name: string; isAdmin: boolean }) {
  const t = useTranslations("nav");
  const path = usePathname();
  const shown = pages.filter((page) => isAdmin || !page.adminOnly);
  const signOut = useMutation({
    mutationFn: async () => {
      await forgetThisBrowser();
      await unwrap(api.POST("/api/v1/auth/logout"));
    },
    // A full load, so no private data stays in memory.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    onSuccess: () => window.location.assign("/login"),
  });
  const item =
    "flex min-h-14 flex-1 flex-col items-center justify-center gap-1 rounded-md text-xs font-semibold md:min-h-11 md:flex-none md:flex-row md:justify-start md:gap-3 md:px-3 md:text-sm";

  return (
    <header className="md:sticky md:top-0 md:flex md:h-dvh md:flex-col md:border-e md:border-line md:bg-surface md:p-4">
      <div className="flex items-center justify-between px-5 pt-5 md:px-3 md:pt-2 md:pb-8">
        <Logo />
        <div className="-me-3 flex">
          <AlertsLink />
          {shown
            .filter((page) => page.onTop)
            .map(({ href, label, icon: Icon }) => (
              <Link
                key={href}
                href={href}
                aria-label={t(label)}
                aria-current={path.startsWith(href) ? "page" : undefined}
                className="grid size-11 place-items-center rounded-md text-muted hover:text-ink aria-[current]:text-action md:hidden"
              >
                <Icon size={20} aria-hidden="true" />
              </Link>
            ))}
          <button
            type="button"
            aria-label={t("signOut")}
            onClick={() => signOut.mutate()}
            className="grid size-11 place-items-center rounded-md text-muted hover:text-ink md:hidden"
          >
            <LogOut size={20} className="rtl:-scale-x-100" aria-hidden="true" />
          </button>
        </div>
      </div>
      <nav
        aria-label={t("main")}
        className="fixed inset-x-0 bottom-0 z-10 flex border-t border-line bg-surface px-2 md:static md:flex-1 md:flex-col md:gap-1 md:border-0 md:px-0"
      >
        {shown.map(({ href, label, icon: Icon, onTop }) => {
          const current =
            href === "/"
              ? path === href
              : path.startsWith(href) ||
                (label === "advice" &&
                  ["/worth-grading", "/graded-prices", "/graded-sales"].includes(path)) ||
                (label === "cards" && path === "/sold");
          return (
            <Link
              key={href}
              href={href}
              aria-current={current ? "page" : undefined}
              className={cn(
                item,
                onTop && "hidden md:flex",
                current ? "text-action md:bg-raised" : "text-muted hover:text-ink",
              )}
            >
              <Icon size={20} aria-hidden="true" />
              {t(label)}
            </Link>
          );
        })}
        <button
          type="button"
          onClick={() => signOut.mutate()}
          className={cn(item, "hidden text-muted hover:text-ink md:mt-auto md:flex")}
        >
          <LogOut size={20} className="rtl:-scale-x-100" aria-hidden="true" />
          <span>{t("signOut")}</span>
        </button>
        <p className="hidden truncate px-3 pt-2 text-sm text-muted md:block" title={name}>
          <bdi>{name}</bdi>
        </p>
      </nav>
      <ErrorNotice error={signOut.error} />
    </header>
  );
}
