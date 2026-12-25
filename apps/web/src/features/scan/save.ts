import { api, unwrap, type NewSide, type Observations } from "@/lib/api/client";
import { combineBorders } from "./borders";
import type { Reading } from "./use-scan";
import { cardFormats } from "./vision/card-format";
import { sides, type Borders } from "./vision/centering";
import type { CardSide } from "./vision/standards";

const round = (value: number, digits: number) => Number(value.toFixed(digits));

/** One measured side in the form the API keeps. */
export function describeSide(
  side: CardSide,
  imageId: string,
  reading: Reading,
  moved: Partial<Borders>,
): NewSide {
  const { complete, widths, errors } = combineBorders(reading, moved);
  const inTwoDigits = (values: Borders) => ({
    top: round(values.top, 2),
    right: round(values.right, 2),
    bottom: round(values.bottom, 2),
    left: round(values.left, 2),
  });
  const pxPerMm = reading.card.width / cardFormats[reading.format].widthMm;
  return {
    side,
    image_id: imageId,
    card_format: reading.format,
    borders: complete ? inTwoDigits(widths) : null,
    evidence: {
      outline: reading.quad.map((p) => ({ x: round(p.x, 1), y: round(p.y, 1) })),
      outline_confidence:
        reading.outlineConfidence === null ? null : round(reading.outlineConfidence, 2),
      border_errors: complete ? inTwoDigits(errors) : null,
      moved_borders: sides.filter((edge) => moved[edge] !== undefined),
      photo: reading.quality.map(({ check, level }) => ({ check, level })),
      light_spots: sides.flatMap((edge) => {
        const wear = reading.wear[edge];
        if (!wear.checked) return [];
        const upright = edge === "left" || edge === "right";
        return wear.marks.slice(0, 50).map((mark) => ({
          edge,
          start: round((upright ? mark.y : mark.x) / pxPerMm, 1),
          length: round((upright ? mark.height : mark.width) / pxPerMm, 1),
        }));
      }),
      unchecked_edges: sides.filter((edge) => !reading.wear[edge].checked),
    },
  };
}

export type SideToSave = {
  side: CardSide;
  reading: Reading;
  moved: Partial<Borders>;
  readPhoto: () => Promise<Blob>;
};

/** Saves one scan. Trying again after a failure does not upload the same photo twice. */
export class ScanSaver {
  private readonly uploaded = new Map<string, string>();

  async save(cardId: string, found: SideToSave[], seen: Observations): Promise<void> {
    const described: NewSide[] = [];
    for (const { side, reading, moved, readPhoto } of found) {
      described.push(
        describeSide(side, await this.upload(cardId, side, reading, readPhoto), reading, moved),
      );
    }
    await unwrap(
      api.POST("/api/v1/cards/{card_id}/assessments", {
        params: { path: { card_id: cardId } },
        body: { ...seen, method: found[0]!.reading.method, sides: described },
      }),
    );
  }

  private async upload(
    cardId: string,
    side: CardSide,
    reading: Reading,
    readPhoto: () => Promise<Blob>,
  ): Promise<string> {
    const key = `${cardId}/${side}/${reading.photoId}`;
    const earlier = this.uploaded.get(key);
    if (earlier) return earlier;
    const photo = await readPhoto();
    const image = await unwrap(
      api.POST("/api/v1/cards/{card_id}/images/{side}", {
        params: { path: { card_id: cardId, side } },
        headers: { "Content-Type": "image/jpeg" },
        // The description calls the body text, because JSON has no type for a file.
        body: photo as unknown as string,
        bodySerializer: (body) => body,
      }),
    );
    this.uploaded.set(key, image.id);
    return image.id;
  }
}
