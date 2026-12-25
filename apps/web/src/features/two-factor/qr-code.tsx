import { encode } from "uqr";

/** Drawn here, so the secret inside it goes to no other service. */
export function QrCode({ value, label }: { value: string; label: string }) {
  const { data, size } = encode(value, { border: 4 });
  const path = data
    .flatMap((row, y) => row.map((dark, x) => (dark ? `M${x} ${y}h1v1h-1z` : "")))
    .join("");
  return (
    // Dark on white in both appearances, because scanners expect it.
    <svg
      role="img"
      aria-label={label}
      viewBox={`0 0 ${size} ${size}`}
      shapeRendering="crispEdges"
      className="mx-auto w-52 max-w-full rounded-md bg-white"
    >
      <path d={path} fill="#000" />
    </svg>
  );
}
