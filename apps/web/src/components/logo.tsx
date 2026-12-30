/**
 * A card with a price that climbs out of it. The same drawing as `app/icon.svg`, on the plain
 * colour of the theme. `iconOnly` leaves the name to a reader.
 */
export function Logo({ iconOnly = false }: { iconOnly?: boolean }) {
  const climb = "M150 338 212 268 262 306 372 160M306 150 382 146 386 222";
  return (
    <span className="inline-flex items-center gap-2.5" dir="ltr">
      <svg viewBox="0 0 512 512" className="size-7 shrink-0" aria-hidden="true">
        <rect width="512" height="512" rx="128" className="fill-fill" />
        <g transform="translate(-42.7 -42.7) scale(1.14)">
          <g transform="rotate(-9 246 262)">
            <rect x="150" y="128" width="196" height="272" rx="26" fill="#fff" />
            <rect x="172" y="150" width="152" height="178" rx="12" fill="#dcdcff" />
            <rect x="172" y="348" width="92" height="16" rx="8" fill="#b9b8f5" />
          </g>
          <g fill="none" strokeLinecap="round" strokeLinejoin="round">
            <path d={climb} stroke="#2a1893" strokeWidth="58" />
            <path d={climb} stroke="#3df0a0" strokeWidth="30" />
          </g>
        </g>
      </svg>
      <span className={iconOnly ? "sr-only" : "text-lg font-semibold tracking-tight"}>
        GradeOrSell
      </span>
    </span>
  );
}
