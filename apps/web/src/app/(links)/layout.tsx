import type { ReactNode } from "react";
import { WelcomeFrame } from "@/components/welcome-frame";

/** Pages that a link in an email opens, whether or not this browser is signed in. */
export default function LinksLayout({ children }: { children: ReactNode }) {
  return <WelcomeFrame>{children}</WelcomeFrame>;
}
