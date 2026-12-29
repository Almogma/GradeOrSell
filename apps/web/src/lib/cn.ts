import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// The names that globals.css adds to the scales of Tailwind.
const twMerge = extendTailwindMerge({
  extend: { theme: { spacing: ["control"], text: ["2xs"] } },
});

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
