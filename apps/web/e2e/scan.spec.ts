import { writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { paintCard, toBmp, toY4m } from "./card-photo";
import { expectAccessible, expectNoSidewaysScroll, failOnPageErrors, register } from "./helpers";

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
  await page.getByRole("link", { name: "Scan" }).click();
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
