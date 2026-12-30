// Draws every picture of the logo from `src/app/icon.svg`: run `node scripts/icons.mjs` after
// changing it, and commit the result. The drawing in `src/components/logo.tsx` is kept by hand.
//
// An installed application takes a new icon only when its address in the manifest is new, so a
// changed logo also needs a new VERSION here and in `src/app/manifest.ts`.
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const VERSION = "v2";

const at = (path) => fileURLToPath(new URL(`../${path}`, import.meta.url));
const rounded = await readFile(at("src/app/icon.svg"), "utf8");
// Phones cut a shape of their own, so they get the whole square.
const square = rounded.replace(' rx="128"', "");
if (square === rounded) throw new Error("icon.svg has no rounded ground to make square");

// The mark of a notification: Android reads only what is transparent and what is not.
const badge = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="86 86 340 340">
  <mask id="m"><rect width="512" height="512" fill="#fff"/>
    <path d="M128 343 199 263 256 306 381 140" fill="none" stroke="#000" stroke-width="74" stroke-linecap="round" stroke-linejoin="round"/>
  </mask>
  <rect x="134" y="104" width="216" height="304" rx="30" transform="rotate(-9 242 256)" fill="#fff" mask="url(#m)"/>
  <path d="M128 343 199 263 256 306 381 140M306 129 393 124 397 211" fill="none" stroke="#fff" stroke-width="38" stroke-linecap="round" stroke-linejoin="round"/>
</svg>`;

const pictures = [
  [rounded, 192, `public/icons/192-${VERSION}.png`],
  [rounded, 512, `public/icons/512-${VERSION}.png`],
  [square, 512, `public/icons/maskable-${VERSION}.png`],
  [badge, 96, "public/icons/badge.png"],
  [square, 180, "src/app/apple-icon.png"],
];

const browser = await chromium.launch();
const page = await browser.newPage();
for (const [svg, size, path] of pictures) {
  await page.setViewportSize({ width: size, height: size });
  await page.setContent(`<style>body{margin:0}svg{display:block;width:100vw}</style>${svg}`);
  await page.screenshot({ path: at(path), omitBackground: true });
}
await browser.close();
