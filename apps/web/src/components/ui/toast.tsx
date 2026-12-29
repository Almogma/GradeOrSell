"use client";

import { CircleCheck, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { createContext, use, useCallback, useMemo, useState, type ReactNode } from "react";
import { Toast as Primitive } from "radix-ui";

const Context = createContext<(text: string) => void>(() => undefined);

/** Says that an action has worked, where the page itself does not show it. */
export const useToast = () => use(Context);

type Message = { id: number; text: string };

export function Toaster({ dir, children }: { dir: "ltr" | "rtl"; children: ReactNode }) {
  const t = useTranslations("common");
  const [messages, setMessages] = useState<Message[]>([]);
  const show = useCallback((text: string) => {
    setMessages((current) => [...current.slice(-2), { id: Date.now() + Math.random(), text }]);
  }, []);
  const label = useMemo(() => t("notifications"), [t]);
  return (
    <Context value={show}>
      <Primitive.Provider
        duration={4000}
        label={label}
        swipeDirection={dir === "rtl" ? "left" : "right"}
      >
        {children}
        {messages.map(({ id, text }) => (
          <Primitive.Root
            key={id}
            onOpenChange={(open) =>
              !open && setMessages((current) => current.filter((item) => item.id !== id))
            }
            className="flex animate-enter items-center gap-2.5 overlay py-1.5 ps-3.5 pe-1.5 text-sm"
          >
            <CircleCheck size={17} aria-hidden="true" className="shrink-0 text-good" />
            <Primitive.Description className="min-w-0 flex-1 wrap-anywhere">
              {text}
            </Primitive.Description>
            <Primitive.Close
              aria-label={t("dismiss")}
              className="grid size-control shrink-0 place-items-center rounded-md text-muted hover:bg-raised hover:text-ink"
            >
              <X size={16} aria-hidden="true" />
            </Primitive.Close>
          </Primitive.Root>
        ))}
        <Primitive.Viewport className="fixed end-4 bottom-20 z-40 grid w-[min(22rem,calc(100vw-2rem))] gap-2 outline-none md:bottom-4" />
      </Primitive.Provider>
    </Context>
  );
}
