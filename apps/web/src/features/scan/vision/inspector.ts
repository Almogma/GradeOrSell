import { cardFormats, type CardFormatKey } from "./card-format";
import { BorderMeter, type BorderReading, type Side } from "./centering";
import { SurfaceCardLocator, type CardLocator } from "./locate";
import type { Quad } from "./geometry";
import { standardChecks, type QualityCheck, type QualityFinding } from "./quality";
import type { Raster } from "./raster";
import { EdgeWearFinder, type WearReading } from "./wear";

/** Stored with results, so that readings from different methods are never mixed. */
export const METHOD_VERSION = "centering-2";

export const PIXELS_PER_MM = 20;

export type Inspection = {
  method: typeof METHOD_VERSION;
  format: CardFormatKey;
  quad: Quad;
  /** Null when a person placed the corners. */
  outlineConfidence: number | null;
  card: Raster;
  quality: QualityFinding[];
  borders: Record<Side, BorderReading>;
  wear: Record<Side, WearReading>;
};

export type InspectorParts = {
  locator: CardLocator;
  checks: QualityCheck[];
  borders: BorderMeter;
  wear: EdgeWearFinder;
};

/** Runs every step on one photo. The steps are passed in, so each can be replaced. */
export class CardInspector {
  constructor(
    private readonly parts: InspectorParts = {
      locator: new SurfaceCardLocator(),
      checks: standardChecks(),
      borders: new BorderMeter(),
      wear: new EdgeWearFinder(),
    },
  ) {}

  /** Null when no card was found; ask the person for the corners and pass them in. */
  inspect(photo: Raster, formatKey: CardFormatKey, corners?: Quad): Inspection | null {
    const format = cardFormats[formatKey];
    const located = corners
      ? { quad: corners, confidence: null }
      : this.parts.locator.locate(photo, format);
    if (!located) return null;
    const card = photo.rectify(
      located.quad,
      format.widthMm * PIXELS_PER_MM,
      format.heightMm * PIXELS_PER_MM,
    );
    const context = { photo, quad: located.quad, card, luma: card.toLuma(), format };
    return {
      method: METHOD_VERSION,
      format: formatKey,
      quad: located.quad,
      outlineConfidence: located.confidence,
      card,
      quality: this.parts.checks.map((check) => check.run(context)),
      borders: this.parts.borders.measure(card, format),
      wear: this.parts.wear.find(card, format),
    };
  }
}
