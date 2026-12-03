/**
 * Back from a listing returns to the same place in the list (2026-12-03).
 *
 * The owner's complaint, mostly on a phone: open a listing halfway down the
 * inventory, press Back, and land at the top. The list here is a real answer
 * from the server, lengthened to 48 cards so there is somewhere to scroll to.
 */
import { test, expect } from "./fixtures.js";

async function aLongList(page) {
  await page.route(/\/api\/items\?/, async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    const first = body.items[0];
    body.items = Array.from({ length: 48 }, (_, n) => ({
      ...first,
      id: first.id + n * 100000,
      title: `Listing number ${n}`,
    }));
    await route.fulfill({ response, json: body });
  });
}

test("Back from a listing returns to the same place in the list", async ({
  signedIn,
}) => {
  await signedIn.setViewportSize({ width: 390, height: 844 });
  await aLongList(signedIn);
  await signedIn.goto("/?availability=all");
  const card = signedIn.locator(".item-card", { hasText: "Listing number 30" });
  await card.scrollIntoViewIfNeeded();
  // Settle, so the position saved is the one the reader is at.
  await signedIn.waitForTimeout(300);
  const before = await signedIn.evaluate(() => window.scrollY);
  expect(before).toBeGreaterThan(1000);

  await card.click();
  await expect(signedIn).toHaveURL(/\/items\//);
  await signedIn.goBack();

  await expect(
    signedIn.locator(".item-card", { hasText: "Listing number 30" }),
  ).toBeVisible();
  await expect
    .poll(() => signedIn.evaluate(() => window.scrollY))
    .toBeGreaterThan(before - 50);
  expect(await signedIn.evaluate(() => window.scrollY)).toBeLessThan(before + 50);
});

test("a fresh visit to the list starts at the top", async ({ signedIn }) => {
  // A bookmark, or the site opened again in the same tab, is not a return to
  // where the last visit was.
  await signedIn.setViewportSize({ width: 390, height: 844 });
  await aLongList(signedIn);
  await signedIn.goto("/?availability=all");
  await signedIn
    .locator(".item-card", { hasText: "Listing number 30" })
    .scrollIntoViewIfNeeded();
  await signedIn.waitForTimeout(300);
  await signedIn.goto("/?availability=all");
  await expect(
    signedIn.locator(".item-card", { hasText: "Listing number 30" }),
  ).toBeAttached();
  await signedIn.waitForTimeout(300);
  expect(await signedIn.evaluate(() => window.scrollY)).toBe(0);
});
