"use client";

import { Info } from "lucide-react";
import { Popover } from "radix-ui";
import type { ReactNode } from "react";

/**
 * The explanation behind a small “i”. It opens with a press and not only on hover, so that it
 * works with a finger and with a keyboard too.
 */
export function Hint({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Popover.Root>
      <Popover.Trigger
        aria-label={label}
        className="relative inline-grid size-4 shrink-0 place-items-center rounded-full align-[-3px] text-muted after:absolute after:-inset-2 hover:text-ink"
      >
        <Info size={14} aria-hidden="true" />
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          sideOffset={6}
          collisionPadding={12}
          aria-label={label}
          className="z-30 max-w-xs animate-enter overlay px-3 py-2.5 text-sm text-ink outline-none"
        >
          {children}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
