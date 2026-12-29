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

const widths = { small: "w-14", tile: "w-full", large: "w-full" };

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
    [own, size === "large" && picture?.large_url, picture?.small_url, picture?.similar_url].filter(
      (each): each is string => Boolean(each),
    ),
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
        size === "small" ? "rounded-md" : "rounded-xl",
        size === "large" && "shadow-2xl ring-1 shadow-black/25 ring-line",
        // Boxes are photographed on white and in every shape.
        card.kind === "sealed" && address && "mat isolate [&>img]:mix-blend-multiply",
        widths[size],
      )}
    >
      {address ? (
        <Photo address={address} alt={size === "large" ? card.name : ""} onError={onError} />
      ) : (
        <Placeholder card={card} isSmall={size === "small"} />
      )}
      {likeness === "similar" && (
        <span className="absolute end-0 bottom-0 rounded-ss bg-surface px-1 text-xs font-semibold text-ink">
          <span aria-hidden="true">≈</span>
          <span className="sr-only">{t("similarPicture")}</span>
        </span>
      )}
    </span>
  );
  if (size !== "large") return shown;
  return (
    <figure className="w-28 shrink-0 sm:w-56 lg:w-64 2xl:w-72">
      {shown}
      {likeness !== "same" && (
        <figcaption className="mt-2 text-sm text-muted">
          {t(likeness === "similar" ? "similarPictureNote" : "translatedPictureNote")}
        </figcaption>
      )}
    </figure>
  );
}
