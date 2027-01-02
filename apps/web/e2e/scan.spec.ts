import { writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { paintCard, toBmp, toY4m } from "./card-photo";
import {
  expectAccessible,
  expectNoSidewaysScroll,
  failOnPageErrors,
  openPage,
  register,
} from "./helpers";

const photo = paintCard();
const cameraFile = join(tmpdir(), `gradeorsell-camera-${process.pid}.y4m`);
writeFileSync(cameraFile, toY4m(photo));

test.use({
  permissions: ["camera"],
  launchOptions: {
    args: [
      "--use-fake-device-for-media-stream",
      "--use-fake-ui-for-media-stream",
      `--use-file-for-fake-video-capture=${cameraFile}`,
    ],
  },
});
failOnPageErrors(test);

const front = (page: Page) => page.getByRole("region", { name: "Front" });

async function openScanner(page: Page) {
  await register(page);
  await openPage(page, "Scan");
  await expect(page.getByRole("heading", { name: "Scan a card" })).toBeVisible();
}

test("a chosen photo is measured, corrected and explained", async ({ page }) => {
  await openScanner(page);
  await expectAccessible(page);
  await page.getByLabel("Photo of the front").setInputFiles({
    name: "card.bmp",
    mimeType: "image/bmp",
    buffer: toBmp(photo),
  });

  // Borders of 3.6 and 2.4 mm are 60/40.
  await expect(front(page).getByText("60/40")).toBeVisible({ timeout: 20_000 });
  await expect(front(page).getByText("50/50")).toBeVisible();
  await expect(front(page).getByText("Outside").first()).toBeVisible();
  await expect(front(page).getByText("1 light spot to check")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  // Changed back before it was measured again: the numbers are of the size that is chosen.
  await expect(front(page).getByText("left 3.6 mm")).toBeVisible();
  const size = page.getByRole("combobox", { name: "Card size" });
  await size.selectOption("small");
  await size.selectOption("standard");
  await expect(front(page).getByText("left 3.6 mm")).toBeVisible({ timeout: 20_000 });

  const line = page.getByRole("slider", { name: "Left border line" });
  await line.focus();
  for (let i = 0; i < 24; i++) await page.keyboard.press("ArrowLeft");
  await expect(front(page).getByText("50/50")).toHaveCount(2);

  await page.getByRole("button", { name: "Correct the outline" }).click();
  await page.getByRole("button", { name: "Top left corner" }).focus();
  await page.keyboard.press("ArrowRight");
  await expectAccessible(page);
  await page.getByRole("button", { name: "Measure" }).click();
  await expect(front(page).getByText("60/40")).toBeVisible({ timeout: 20_000 });
});

test("the live camera guides, takes a photo and measures it", async ({ page }) => {
  await openScanner(page);
  await front(page).getByRole("button", { name: "Open camera" }).click();
  const camera = page.getByRole("dialog", { name: "Photograph the front" });
  await expect(camera.getByText("Hold still and take the photo")).toBeVisible({ timeout: 20_000 });
  await expectAccessible(page);
  await camera.getByRole("button", { name: "Take photo" }).click();
  await expect(camera).toBeHidden();
  await expect(front(page).getByText("60/40")).toBeVisible({ timeout: 20_000 });
});

test("a file that is not an image is refused with a reason", async ({ page }) => {
  await openScanner(page);
  await page.getByLabel("Photo of the front").setInputFiles({
    name: "notes.jpg",
    mimeType: "image/jpeg",
    buffer: Buffer.from("not an image"),
  });
  await expect(front(page).getByText("could not be opened")).toBeVisible();
});

/** Prints a collector number in the lower right corner of the painted card. */
async function printNumber(page: Page, number: string): Promise<Buffer> {
  const encoded = await page.evaluate(
    async ({ source, text }) => {
      const image = new Image();
      image.src = `data:image/bmp;base64,${source}`;
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = image.width;
      canvas.height = image.height;
      const context = canvas.getContext("2d")!;
      context.drawImage(image, 0, 0);
      context.fillStyle = "#111111";
      context.fillRect(850, 1385, 260, 62);
      context.fillStyle = "#f4f4f4";
      context.font = "bold 34px sans-serif";
      context.fillText(text, 880, 1428);
      return canvas.toDataURL("image/png").split(",")[1]!;
    },
    { source: toBmp(photo).toString("base64"), text: number },
  );
  return Buffer.from(encoded, "base64");
}

test("a scan is saved to a card and shown on its page", async ({ page }) => {
  await openScanner(page);
  await page.getByRole("link", { name: "Scans and official grades" }).click();
  await expect(page.getByText("No scanned card has a grade yet.")).toBeVisible();
  await page.getByRole("main").getByRole("link", { name: "Scan" }).click();
  const collection = await page.request.post("/api/v1/collections", { data: { name: "Raw" } });
  const card = { game: "one-piece", set_code: "OP99", language: "ja" };
  for (const [number, name] of [
    ["OP99-001", "Invented Captain"],
    ["OP99-002", "Invented Cook"],
  ]) {
    await page.request.post("/api/v1/cards", {
      data: {
        card: { ...card, number, name },
        copy_info: { collection_id: (await collection.json()).id },
      },
    });
  }

  const files = { front: await printNumber(page, "OP99-001"), back: toBmp(photo) };
  for (const side of ["front", "back"] as const) {
    await page.getByLabel(`Photo of the ${side}`).setInputFiles({
      name: "card",
      mimeType: side === "front" ? "image/png" : "image/bmp",
      buffer: files[side],
    });
  }
  await expect(page.getByText("60/40")).toHaveCount(2, { timeout: 20_000 });
  // The number read from the photo finds the card without typing.
  await expect(page.getByText("The number looks like OP99-001.")).toBeVisible({ timeout: 20_000 });
  await expect(page.getByRole("button", { name: /Invented Cook/ })).toBeHidden();
  await page.getByRole("button", { name: /Invented Captain/ }).click();
  await page.getByLabel("Edges").selectOption("minor");
  await page.getByLabel("Notes").fill("Nick at the top");
  await expectAccessible(page);
  await page.getByRole("button", { name: "Save scan" }).click();
  await expect(page.getByText("The scan was saved.")).toBeVisible({ timeout: 20_000 });

  await page.getByRole("link", { name: "Open the card" }).click();
  await expect(page.getByRole("heading", { name: "Invented Captain" })).toBeVisible();
  const scans = page.getByRole("region", { name: "Scan history" });
  await expect(scans.getByText("60/40")).toHaveCount(2);
  await expect(scans.getByText("Minor flaw")).toBeVisible();
  await expect(scans.getByText("Nick at the top")).toBeVisible();
  const picture = scans.getByRole("img", { name: "Photo of the front" });
  await picture.scrollIntoViewIfNeeded();
  await expect
    .poll(() => picture.evaluate((image: HTMLImageElement) => image.naturalWidth))
    .toBeGreaterThan(300);
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);

  // Once the card is graded, its scan is shown beside the grade.
  const cardUrl = `/api/v1/cards/${page.url().split("/").at(-1)}`;
  const saved = await (await page.request.get(cardUrl)).json();
  const setGrade = async (grading_company: string | null, grade: string | null) => {
    const response = await page.request.put(cardUrl, {
      data: { card: saved.card, copy_info: { ...saved.copy_info, grading_company, grade } },
    });
    expect(response.ok()).toBe(true);
    await page.reload();
  };
  await setGrade("PSA", "10");
  await scans.getByRole("link", { name: "Scans and official grades" }).click();
  await expect(page.getByText("Received a 10, but the centering was measured")).toBeVisible();
  await expect(page.getByText("Fewer than 30 cards could be checked")).toBeVisible();
  await expectAccessible(page);
  await expectNoSidewaysScroll(page);
  await page.getByRole("link", { name: /Invented Captain/ }).click();
  await expect(scans.getByText("Nick at the top")).toBeVisible();
  await setGrade(null, null);

  await scans.getByRole("button", { name: "Delete scan" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete scan" }).click();
  await expect(scans.getByText("No scans yet.")).toBeVisible();
  await scans.getByRole("link", { name: "Scan this card" }).click();
  await expect(page).toHaveURL(/\/scan\?card=/);
});
