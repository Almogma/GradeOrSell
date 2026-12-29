/**
 * The grade ladder in a graded card's holder: three steps up, which is what the application
 * is about. `iconOnly` leaves the name to a reader.
 */
export function Logo({ iconOnly = false }: { iconOnly?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2.5" dir="ltr">
      <svg viewBox="0 0 24 24" className="size-7 shrink-0" aria-hidden="true">
        <rect width="24" height="24" rx="6" className="fill-fill" />
        <rect x="5" y="13" width="3.6" height="6" rx="1" fill="#fff" fillOpacity=".55" />
        <rect x="10.2" y="9.5" width="3.6" height="9.5" rx="1" fill="#fff" fillOpacity=".78" />
        <rect x="15.4" y="5" width="3.6" height="14" rx="1" fill="#fff" />
      </svg>
      <span className={iconOnly ? "sr-only" : "text-lg font-semibold tracking-tight"}>
        GradeOrSell
      </span>
    </span>
  );
}
