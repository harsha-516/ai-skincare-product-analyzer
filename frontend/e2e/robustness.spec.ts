import { expect, expectClean, test } from "./fixtures";

test.describe("robustness", () => {
  test("a malformed #hash does not white-screen the app", async ({ page, problems }) => {
    await page.goto("/products#%E0%A4%A");
    await expect(page.locator("h1")).toBeVisible();
    await expect(page.locator("footer")).toBeVisible();
    await expectClean(page, problems);
  });

  test("an ingredient key containing a slash opens its page", async ({ page, request, problems }) => {
    const list = await (await request.get("/api/ingredients?q=acrylates/c10-30&limit=5")).json();
    const item = list.items.find((i: { key: string }) => i.key.includes("/"));
    expect(item, "catalogue has a slash key").toBeTruthy();
    const response = await page.goto(`/ingredients/${encodeURIComponent(item.key)}`);
    expect(response?.status()).toBe(200);
    await expect(page.locator("h1")).toContainText(item.name);
    await expect(page.getByText("Something went wrong")).toHaveCount(0);
    await page.waitForLoadState("networkidle");
    await expectClean(page, problems);
  });

  test("each page has its own meta description", async ({ page }) => {
    await page.goto("/ingredients");
    await expect(page.locator('meta[name="description"]')).toHaveAttribute("content", /EU CosIng functions/);
    await page.goto("/products");
    await expect(page.locator('meta[name="description"]')).toHaveAttribute("content", /Browse face-care products/);
  });

  test("HEAD works on the SPA and on static files", async ({ request }) => {
    expect((await request.head("/")).status()).toBe(200);
    expect((await request.head("/ort/ort-wasm-simd-threaded.jsep.wasm")).status()).toBe(200);
    expect((await request.head("/models/acne/config.json")).status()).toBe(200);
  });
});
