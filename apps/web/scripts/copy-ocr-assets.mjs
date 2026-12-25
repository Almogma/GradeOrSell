/**
 * Copies the text reader's files into public/ocr, so that the browser loads them from this
 * application and not from a third party. They come from pinned packages, not from Git.
 */
import { copyFileSync, mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const target = join(dirname(fileURLToPath(import.meta.url)), "../public/ocr");
const here = createRequire(import.meta.url);
const reader = dirname(here.resolve("tesseract.js/package.json"));
const core = dirname(createRequire(join(reader, "package.json")).resolve("tesseract.js-core"));
const language = dirname(here.resolve("@tesseract.js-data/eng/package.json"));

mkdirSync(target, { recursive: true });
const copy = (from, name) => copyFileSync(from, join(target, name));
copy(join(reader, "dist/worker.min.js"), "worker.min.js");
copy(join(reader, "dist/worker.min.js.LICENSE.txt"), "worker.min.js.LICENSE.txt");
copy(join(core, "LICENSE"), "LICENSE.txt");
copy(join(language, "4.0.0_best_int/eng.traineddata.gz"), "eng.traineddata.gz");
// One file per level of processor support. A browser downloads only its own.
for (const kind of ["lstm", "simd-lstm", "relaxedsimd-lstm"]) {
  copy(join(core, `tesseract-core-${kind}.wasm.js`), `tesseract-core-${kind}.wasm.js`);
}
