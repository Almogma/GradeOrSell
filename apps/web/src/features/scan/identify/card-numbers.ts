/** What the reader confuses in small print, by what the position needs. */
const asDigit: Record<string, string> = {
  O: "0",
  Q: "0",
  D: "0",
  I: "1",
  L: "1",
  Z: "2",
  S: "5",
  B: "8",
};
const asLetter: Record<string, string> = { "0": "O", "1": "I", "5": "S", "8": "B" };

function digits(text: string): string | null {
  const mapped = [...text].map((c) => asDigit[c] ?? c).join("");
  return /^\d+$/.test(mapped) ? mapped : null;
}

/** The set part of a number such as OP05-119: letters, then usually two digits. */
function setCode(text: string): string | null {
  const end = text.length > 2 ? digits(text.slice(-2)) : null;
  let start = end ? text.slice(0, -2) : text;
  // "OP05" is sometimes read as "OPO05", with the zero counted twice.
  if (end?.startsWith("0")) start = start.replace(/(?<=[A-Z]{2})[O0]$/, "");
  // Text printed just before the number may have been read as part of it.
  const letters =
    /[A-Z]{2,4}$/.exec(start)?.[0] ?? [...start].map((c) => asLetter[c] ?? c).join("");
  if (!/^[A-Z]{1,4}$/.test(letters)) return null;
  // Specks beside the print are read as letters: "NOP16" is OP16.
  return (/(?:OP|EB|ST|PRB)$/.exec(letters)?.[0] ?? letters) + (end ?? "");
}

/** A number, a slash read as a digit, and the size of a set, which has never reached 400 cards. */
const LOST_SLASH = /(?<!\d)\d?(\d{3})[1478Y]([0-3]\d{2})\d{0,3}(?!\d)/g;

/**
 * Collector numbers in text read from a card, most often read first. Two forms are known:
 * `OP05-119` (One Piece and other Bandai games) and `136/189` (Pokémon and others).
 */
export function findCardNumbers(text: string): string[] {
  const upper = text.toUpperCase().replace(/[–—]/g, "-");
  const found = new Map<string, number>();
  const count = (number: string) => found.set(number, (found.get(number) ?? 0) + 1);
  for (const [, before, after] of upper.matchAll(/([A-Z0-9]{1,7})\s?-\s?([A-Z0-9]{3})/g)) {
    const set = setCode(before!);
    const number = digits(after!);
    if (set && number) count(`${set}-${number}`);
  }
  // The hyphen is thin and sometimes lost. Letters and five digits leave no doubt.
  for (const [, set, number] of upper.matchAll(/\b([A-Z]{2,4}\d{2})(\d{3})(?!\d)/g)) {
    count(`${set}-${number}`);
  }
  // The slash leans like a 7 and is read as one beside itself: "2067/165" is 206/165.
  for (const [, number, total] of upper.matchAll(/(\d{3})7\/(\d{2,3})/g)) {
    count(`${number}/${total}`);
  }
  for (const [, before, after] of upper.matchAll(/([A-Z0-9]{1,3})\s?\/\s?([A-Z0-9]{2,3})/g)) {
    const number = digits(before!);
    const total = digits(after!);
    if (number && total) count(`${number}/${total}`);
  }
  if (found.size === 0) {
    // Or as a digit in its place, at times with a speck before it or the stars of the rarity
    // after it: "1357131" is 135/131. Any long number may look like this, so it only counts
    // when nothing clearer was read.
    for (const [, number, total] of upper.matchAll(LOST_SLASH)) count(`${number}/${total}`);
  }
  // A reading that missed digits at an end supports the whole number: "30/191" is 230/191.
  for (const [number, times] of [...found]) {
    const whole = [...found.keys()].find(
      (other) => other.length > number.length && other.includes(number),
    );
    if (!whole) continue;
    found.set(whole, found.get(whole)! + times);
    found.delete(number);
  }
  return [...found].sort((a, b) => b[1] - a[1]).map(([number]) => number);
}
