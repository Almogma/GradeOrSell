"use client";

import { useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { GameColor, useGame } from "@/features/games/game";
import type { Card } from "@/lib/api/client";
import { cn } from "@/lib/cn";

/** The first of these pictures that loads. Without any, what is inside. */
export function Picture({
  addresses,
  alt = "",
  className,
  children,
}: {
  addresses: readonly string[];
  alt?: string;
  className?: string;
  children?: ReactNode;
}) {
  const [failed, setFailed] = useState<readonly string[]>([]);
  const address = addresses.find((each) => !failed.includes(each));
  if (!address) return children;
  return (
    // Photos are private, and product pictures stay at their source. The optimizer would need
    // a copy of both.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      key={address}
      src={address}
      alt={alt}
      loading="lazy"
      // The source learns which picture was loaded, but not from which page.
      referrerPolicy="no-referrer"
      onError={() => setFailed([...failed, address])}
      className={cn("size-full object-contain", className)}
    />
  );
}

/** Where there is no picture: the number, in the colour of the game. */
function Placeholder({ card, isSmall }: { card: Card["card"]; isSmall: boolean }) {
  const game = useGame(card.game);
  return (
    <GameColor
      game={game}
      className={cn(
        "label-type grid size-full place-items-center bg-game-soft text-center text-game",
        isSmall ? "p-0.5 text-[0.6rem] leading-tight" : "px-2",
      )}
    >
      <bdi aria-hidden="true" className="max-w-full break-words">
        {isSmall ? game?.mark : card.number || card.set_code || game?.mark}
      </bdi>
    </GameColor>
  );
}

const widths = { small: "w-11", tile: "w-full", large: "w-32 sm:w-56" };

/** What the item looks like: the owner's own photo, else the product picture. */
export function CardPicture({
  item,
  size = "small",
}: {
  item: Pick<Card, "card" | "picture" | "photo_id">;
  size?: keyof typeof widths;
}) {
  const t = useTranslations("cards");
  const { card, picture, photo_id: photo } = item;
  const addresses = [
    photo && `/api/v1/card-images/${photo}?small=true`,
    size === "large" && picture?.large_url,
    picture?.small_url,
  ].filter((address) => typeof address === "string");
  return (
    <span
      className={cn(
        "relative grid aspect-[63/88] shrink-0 place-items-center overflow-hidden bg-raised",
        size === "small" ? "rounded" : "rounded-lg",
        // Boxes are photographed on white and in every shape.
        card.kind === "sealed" && addresses.length > 0 && "bg-white",
        widths[size],
      )}
    >
      <Picture addresses={addresses} alt={size === "large" ? card.name : ""}>
        <Placeholder card={card} isSmall={size === "small"} />
      </Picture>
      {!photo && picture?.likeness === "similar" && (
        <span className="absolute end-0 bottom-0 rounded-ss bg-surface px-1 text-xs font-semibold text-ink">
          <span aria-hidden="true">≈</span>
          <span className="sr-only">{t("similarPicture")}</span>
        </span>
      )}
    </span>
  );
}

/** What to know about the picture on the card's page. Nothing when it shows this printing. */
export function PictureNote({ picture }: { picture: Card["picture"] }) {
  const t = useTranslations("cards");
  if (!picture || picture.likeness === "same") return null;
  return (
    <p className="text-sm text-muted">
      {t(picture.likeness === "similar" ? "similarPictureNote" : "translatedPictureNote")}
    </p>
  );
}
