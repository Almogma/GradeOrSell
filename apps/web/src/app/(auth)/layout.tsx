import { redirect } from "next/navigation";
import type { ReactNode } from "react";
import { WelcomeFrame } from "@/components/welcome-frame";
import { findUser } from "@/lib/api/server";

export default async function AuthLayout({ children }: { children: ReactNode }) {
  if (await findUser()) redirect("/");
  return <WelcomeFrame>{children}</WelcomeFrame>;
}
