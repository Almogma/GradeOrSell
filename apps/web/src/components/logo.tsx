/** A graded card in its holder: the label on top, the card below. */
export function Logo() {
  return (
    <span className="inline-flex items-center gap-2.5" dir="ltr">
      <svg viewBox="0 0 22 30" className="h-7 w-auto" aria-hidden="true">
        <rect width="22" height="30" rx="4" className="fill-action" />
        <rect x="3" y="3" width="16" height="6" rx="1.5" className="fill-on-action" />
        <rect x="3.5" y="12" width="15" height="15" rx="1.5" className="fill-page" />
        <path d="m6 23.5 5-7.5 5 7.5Z" className="fill-action" />
      </svg>
      <span className="label-type text-lg">GradeOrSell</span>
    </span>
  );
}
