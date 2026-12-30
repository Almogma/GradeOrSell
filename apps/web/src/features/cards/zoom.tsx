"use client";

import { Maximize2, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { Dialog as Primitive } from "radix-ui";
import type { ComponentProps } from "react";
import { CardPicture } from "./picture";

/** The picture of the card, and the same one as large as the screen allows. */
export function ZoomPicture({
  item,
  size = "large",
}: {
  item: ComponentProps<typeof CardPicture>["item"];
  size?: "medium" | "large";
}) {
  const t = useTranslations("cards");
  const common = useTranslations("common");
  const hasPicture = Boolean(item.photo_id ?? item.picture);
  if (!hasPicture) return <CardPicture item={item} size={size} />;
  return (
    <Primitive.Root>
      <div className="group relative">
        <CardPicture item={item} size={size} />
        <Primitive.Trigger
          aria-label={t("zoom", { name: item.card.name })}
          className="absolute inset-x-0 top-0 aspect-[63/88] cursor-zoom-in rounded-lg"
        >
          {size === "large" && (
            <span className="absolute end-1.5 top-1.5 grid size-7 place-items-center rounded-md bg-surface/90 text-ink opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100 pointer-coarse:opacity-100">
              <Maximize2 size={14} aria-hidden="true" />
            </span>
          )}
        </Primitive.Trigger>
      </div>
      <Primitive.Portal>
        <Primitive.Overlay className="fixed inset-0 z-30 bg-[#060910]/85" />
        <Primitive.Content
          aria-describedby={undefined}
          className="fixed inset-0 z-30 grid animate-enter place-items-center p-4"
        >
          <Primitive.Title className="sr-only">{item.card.name}</Primitive.Title>
          <Primitive.Close
            aria-label={common("dismiss")}
            className="absolute inset-0 cursor-zoom-out"
          >
            <span className="absolute end-4 top-4 grid size-11 place-items-center rounded-md bg-surface text-ink">
              <X size={20} aria-hidden="true" />
            </span>
          </Primitive.Close>
          <div className="pointer-events-none w-[min(90vw,calc(86dvh*63/88))]">
            <CardPicture item={item} size="large" />
          </div>
        </Primitive.Content>
      </Primitive.Portal>
    </Primitive.Root>
  );
}
