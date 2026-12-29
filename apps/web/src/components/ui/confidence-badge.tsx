import { useTranslations } from "next-intl";
import type { Confidence } from "@/lib/api/client";
import { Badge, type Tone } from "./badge";

const tones: Record<Confidence["level"], Tone> = { high: "good", medium: "neutral", low: "warn" };

/** How far a number can be trusted, in one word. Its doubts are in the title and for a reader. */
export function ConfidenceBadge({ confidence }: { confidence: Confidence }) {
  const t = useTranslations("confidence");
  const doubts = confidence.doubts.map((doubt) => t(doubt)).join(", ");
  return (
    <span title={doubts || undefined}>
      <Badge tone={tones[confidence.level]}>{t(`short_${confidence.level}`)}</Badge>
      {doubts && <span className="sr-only">: {doubts}</span>}
    </span>
  );
}
