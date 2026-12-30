"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { GameColor, useGame } from "@/features/games/game";
import type { Card } from "@/lib/api/client";
import { cn } from "@/lib/cn";

/** The first of these addresses that loads, and what to do when it does not. */
function useFirstThatLoads(addresses: readonly string[]) {
  const [failed, setFailed] = useState<readonly string[]>([]);
  const address = addresses.find((each) => !failed.includes(each));
  return { address, onError: () => address && setFailed([...failed, address]) };
}

function Photo({
  address,
  alt = "",
  onError,
}: {
  address: string;
  alt?: string;
  onError: () => void;
}) {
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
      onError={onError}
      className="size-full object-contain"
    />
  );
}

/** The first of these product pictures that loads. Without any, nothing. */
export function Picture({ addresses }: { addresses: readonly string[] }) {
  const { address, onError } = useFirstThatLoads(addresses);
  return address && <Photo address={address} onError={onError} />;
}

/** Where there is no picture: the number, in the colour of the game. */
function Placeholder({ card, isSmall }: { card: Card["card"]; isSmall: boolean }) {
  const game = useGame(card.game);
  return (
    <GameColor
      game={game}
      className={cn(
        "grid size-full place-items-center bg-game-soft text-center font-semibold text-game",
        isSmall ? "p-0.5 text-[0.6rem] leading-tight" : "px-2",
      )}
    >
      <bdi aria-hidden="true" className="max-w-full wrap-anywhere">
        {isSmall ? game?.mark : card.number || card.set_code || game?.mark}
      </bdi>
    </GameColor>
  );
}

const widths = { tiny: "w-full", small: "w-10", medium: "w-16", tile: "w-full", large: "w-full" };
const corners = {
  tiny: "rounded-sm",
  small: "rounded-md",
  medium: "rounded-md",
  tile: "rounded-lg",
  large: "rounded-lg",
};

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
  const own = photo && `/api/v1/card-images/${photo}?small=true`;
  const { address, onError } = useFirstThatLoads(
    [
      own,
      size === "large" && picture?.large_url,
      picture?.small_url,
      // The source has some pictures in the large size only.
      picture?.large_url,
      picture?.similar_url,
    ].filter((each): each is string => Boolean(each)),
  );
  const likeness =
    !address || address === own
      ? "same"
      : address === picture?.similar_url
        ? "similar"
        : picture?.likeness;
  const shown = (
    <span
      className={cn(
        "relative grid aspect-[63/88] shrink-0 place-items-center overflow-hidden bg-raised",
        corners[size],
        // Boxes are photographed on white and in every shape. The ground tints that white.
        card.kind === "sealed" && address && "isolate bg-photo [&>img]:mix-blend-multiply",
        widths[size],
      )}
    >
      {address ? (
        <Photo address={address} alt={size === "large" ? card.name : ""} onError={onError} />
      ) : (
        <Placeholder card={card} isSmall={size === "small" || size === "tiny"} />
      )}
      {likeness === "similar" && (
        <span
          title={t("similarPicture")}
          className={cn(
            "absolute end-0 bottom-0 rounded-ss bg-surface font-semibold text-ink",
            size === "tiny" ? "px-0.5 text-2xs leading-none" : "px-1 text-xs",
          )}
        >
          <span aria-hidden="true">≈</span>
          <span className="sr-only">{t("similarPicture")}</span>
        </span>
      )}
    </span>
  );
  if (size !== "large") return shown;
  return (
    <figure className="w-full">
      {shown}
      {likeness !== "same" && (
        <figcaption className="mt-2 text-xs text-muted">
          {t(likeness === "similar" ? "similarPictureNote" : "translatedPictureNote")}
        </figcaption>
      )}
    </figure>
  );
}
