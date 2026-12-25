import Link from "next/link";
import { parseAnswer, type Piece } from "./parse";

function Line({ pieces }: { pieces: Piece[] }) {
  return pieces.map((piece, index) =>
    typeof piece === "string" ? (
      piece
    ) : (
      <Link
        key={index}
        href={`/cards/${piece.card}`}
        className="font-semibold text-action underline underline-offset-2"
      >
        <bdi>{piece.text}</bdi>
      </Link>
    ),
  );
}

export function Answer({ text }: { text: string }) {
  return (
    // One direction for all of it, so that a line of card names does not turn around.
    <div dir="auto" className="grid gap-3 break-words">
      {parseAnswer(text).map(({ kind, lines }, index) =>
        kind === "list" ? (
          <ul key={index} className="grid list-disc gap-1 ps-5">
            {lines.map((pieces, line) => (
              <li key={line}>
                <Line pieces={pieces} />
              </li>
            ))}
          </ul>
        ) : (
          lines.map((pieces, line) => (
            <p key={`${index}-${line}`}>
              <Line pieces={pieces} />
            </p>
          ))
        ),
      )}
    </div>
  );
}
