"use client";

import { ArrowDownToLine, Plus, ScanLine, SquarePen } from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Logo } from "@/components/logo";
import { Button } from "@/components/ui/button";
import { Menu, MenuItem } from "@/components/ui/menu";
import { AlertsLink } from "@/features/alerts/alerts-link";
import type { Sidebar as SidebarState } from "@/i18n/config";
import type { Preferences } from "@/lib/api/client";
import { rememberDisplay } from "@/lib/display-cookies";
import { BottomBar } from "./bottom-bar";
import { Search } from "./search";
import { ErrorNotice } from "@/components/ui/notice";
import { ThemeButton, useTheme } from "./theme";
import { Sidebar } from "./sidebar";
import { UserMenu } from "./user-menu";

/** What stays in place around every page. The server knows the width of the sidebar. */
export function Shell({
  name,
  preferences,
  isAdmin,
  sidebar,
  children,
}: {
  name: string;
  preferences: Preferences;
  isAdmin: boolean;
  sidebar: SidebarState;
  children: ReactNode;
}) {
  const [width, setWidth] = useState(sidebar);
  const { theme, choose, error } = useTheme(preferences);
  const toggle = () => {
    const next = width === "open" ? "narrow" : "open";
    setWidth(next);
    rememberDisplay({ sidebar: next });
  };
  return (
    <div
      data-sidebar={width}
      className="group/shell min-h-dvh pb-16 md:grid md:grid-cols-[3.75rem_minmax(0,1fr)] md:pb-0 lg:data-[sidebar=open]:grid-cols-[14rem_minmax(0,1fr)]"
    >
      <Sidebar isAdmin={isAdmin} onToggle={toggle} />
      <div className="min-w-0">
        <header className="sticky top-0 z-10 flex h-13 items-center border-b sm:gap-2 border-line bg-page px-4 sm:px-5 xl:px-6">
          <Link href="/" className="flex rounded-md md:hidden">
            <Logo />
          </Link>
          <div className="flex min-w-0 flex-1 justify-end sm:justify-start">
            <Search isAdmin={isAdmin} />
          </div>
          <AddMenu />
          <AlertsLink />
          <ThemeButton theme={theme} onChange={choose} />
          <UserMenu name={name} theme={theme} onTheme={choose} />
          <div className="fixed end-4 top-16 z-30 max-w-xs empty:hidden">
            <ErrorNotice error={error} />
          </div>
        </header>
        <main
          id="content"
          tabIndex={-1}
          className="mx-auto w-full max-w-[150rem] px-4 pt-5 pb-10 outline-none sm:px-5 xl:px-6"
        >
          {children}
        </main>
      </div>
      <BottomBar isAdmin={isAdmin} />
    </div>
  );
}

/** The three ways a card comes into the collection. */
function AddMenu() {
  const t = useTranslations("nav");
  const ways = [
    { href: "/cards/new", label: t("addByHand"), icon: SquarePen },
    { href: "/scan", label: t("addByScan"), icon: ScanLine },
    { href: "/import", label: t("addByFile"), icon: ArrowDownToLine },
  ];
  return (
    <div className="hidden sm:block">
      <Menu
        trigger={
          <Button>
            <Plus size={16} aria-hidden="true" />
            {t("add")}
          </Button>
        }
      >
        {ways.map(({ href, label, icon: Icon }) => (
          <MenuItem key={href} asChild>
            <Link href={href}>
              <Icon size={16} aria-hidden="true" />
              {label}
            </Link>
          </MenuItem>
        ))}
      </Menu>
    </div>
  );
}
