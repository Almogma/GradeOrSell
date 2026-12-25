export type Piece = string | { card: string; text: string };
export type Block = { kind: "paragraph"; lines: Piece[][] } | { kind: "list"; lines: Piece[][] };

const LINK = /\[([^\]\n]+)\]\(\/cards\/([0-9a-f-]{36})\)/g;
const ITEM = /^\s*[-•*]\s+/;

function pieces(line: string): Piece[] {
  const found: Piece[] = [];
  let end = 0;
  for (const link of line.matchAll(LINK)) {
    if (link.index > end) found.push(line.slice(end, link.index));
    found.push({ text: link[1]!, card: link[2]! });
    end = link.index + link[0].length;
  }
  if (end < line.length) found.push(line.slice(end));
  return found;
}

/** Paragraphs, lists and links to cards. Everything else stays the text that it is. */
export function parseAnswer(answer: string): Block[] {
  const blocks: Block[] = [];
  let isNew = true;
  for (const line of answer.split("\n")) {
    if (!line.trim()) {
      isNew = true;
      continue;
    }
    const kind = ITEM.test(line) ? "list" : "paragraph";
    const last = blocks.at(-1);
    const words = pieces(line.replace(ITEM, "").trim());
    // An empty line between two items does not end their list.
    if (last?.kind === kind && (kind === "list" || !isNew)) last.lines.push(words);
    else blocks.push({ kind, lines: [words] });
    isNew = false;
  }
  return blocks;
}
