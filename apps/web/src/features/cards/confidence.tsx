import { useTranslations } from "next-intl";
import type { Confidence } from "@/lib/api/client";

/** How far a value can be trusted, in words, with everything that speaks against it. */
export function ConfidenceNote({ confidence }: { confidence: Confidence }) {
  const t = useTranslations("confidence");
  return (
    <span>
      <span className="font-semibold">{t(confidence.level)}</span>
      {confidence.doubts.map((doubt) => (
        <span key={doubt}> · {t(doubt)}</span>
      ))}
    </span>
  );
}
