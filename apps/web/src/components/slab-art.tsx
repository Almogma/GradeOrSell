/** Original artwork: a graded card in its holder. Decorative, with no real card or grade. */
export function SlabArt() {
  return (
    <svg viewBox="0 0 300 470" className="h-auto w-full max-w-72" aria-hidden="true">
      <defs>
        <linearGradient id="foil" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#93a6ff" />
          <stop offset=".45" stopColor="#3f5cf0" />
          <stop offset="1" stopColor="#16227a" />
        </linearGradient>
        <clipPath id="art">
          <rect x="50" y="150" width="200" height="270" rx="6" />
        </clipPath>
      </defs>
      <rect x="2" y="2" width="296" height="466" rx="22" fill="#ffffff" fillOpacity=".08" />
      <rect
        x="2"
        y="2"
        width="296"
        height="466"
        rx="22"
        fill="none"
        stroke="#ffffff"
        strokeOpacity=".45"
        strokeWidth="2"
      />
      <rect x="24" y="24" width="252" height="76" rx="8" fill="#ffffff" />
      <rect x="38" y="40" width="104" height="9" rx="2" fill="#121722" />
      <rect x="38" y="57" width="138" height="6" rx="2" fill="#9aa6bb" />
      <rect x="38" y="70" width="86" height="6" rx="2" fill="#9aa6bb" />
      <path d="m222 78 18-28 18 28Z" fill="#2340d9" />
      <rect x="24" y="116" width="252" height="330" rx="10" fill="#0c0f15" fillOpacity=".45" />
      <rect x="40" y="132" width="220" height="298" rx="10" fill="#e8ecf4" />
      <g clipPath="url(#art)">
        <rect x="50" y="150" width="200" height="270" fill="url(#foil)" />
        <circle cx="150" cy="250" r="62" fill="#e8ecf4" />
        <path d="m30 420 82-128 52 78 34-50 92 100Z" fill="#0c0f15" />
        <path d="m112 292 22 34-18-7-14 13-12-6Z" fill="#e8ecf4" />
        <path d="M-20 260 170 90h34L-20 300Z" fill="#ffffff" fillOpacity=".2" />
      </g>
    </svg>
  );
}
