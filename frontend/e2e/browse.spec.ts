import { expect, expectClean, test } from "./fixtures";

test.describe("products list", () => {
  test("filters and pagination live in the URL", async ({ page, request, problems }) => {
    const meta = await (await request.get("/api/meta")).json();
    const brand = Object.keys(meta.brand_counts)[0] as string;

    await page.goto("/products");
    await expect(page.locator("h1")).toHaveCount(1);
    const cards = page.locator("a.product-card");
    await expect(cards).toHaveCount(24);
    await expect(page.getByText(`${meta.products} products`)).toBeVisible();

    // pagination: next, URL, reload keeps the page, previous
    await page.getByRole("button", { name: "Next page" }).click();
    await expect(page).toHaveURL(/[?&]page=2/);
    const second = await cards.first().getAttribute("href");
    await page.reload();
    await expect(page).toHaveURL(/[?&]page=2/);
    await expect(cards.first()).toHaveAttribute("href", second as string);
    await page.getByRole("button", { name: "Previous page" }).click();
    await expect(page).not.toHaveURL(/page=2/);

    // a filter resets to page 1, shows a removable chip, and is shareable
    await page.goto(`/products?page=2&concern=acne&brand=${encodeURIComponent(brand)}`);
    await expect(page.getByRole("button", { name: `Remove ${brand}` })).toBeVisible();
    await expect(page.getByRole("button", { name: "Remove Breakouts" })).toBeVisible();
    const filtered = await (await request.get(
      `/api/products?concern=acne&brand=${encodeURIComponent(brand)}&page_size=1`)).json();
    await expect(page.getByText(`${filtered.total} product`)).toBeVisible();
    await page.getByRole("button", { name: "Remove Breakouts" }).click();
    await expect(page).toHaveURL(new RegExp(`brand=${encodeURIComponent(brand).replace(/%20/g, "(%20|\\+)")}`));
    await expect(page).not.toHaveURL(/concern=/);

    await page.getByRole("button", { name: "Clear all filters" }).click();
    await expect(page).toHaveURL(/\/products$/);
    await expectClean(page, problems);
  });

  test("unknown filter values in the URL are dropped", async ({ page }) => {
    await page.goto("/products?concern=bogus&skin_type=purple&avoid=nonsense&avoid=parabens");
    await expect(page).toHaveURL(/\/products\?avoid=parabens$/);
    await expect(page.locator("a.product-card").first()).toBeVisible();
  });

  test("search narrows the list and sets the sort to relevance", async ({ page }) => {
    await page.goto("/products");
    await page.getByRole("searchbox").fill("niacinamide");
    await expect(page).toHaveURL(/q=niacinamide.*sort=relevance|sort=relevance.*q=niacinamide/);
    await expect(page.locator("a.product-card").first()).toBeVisible();
  });
});

test.describe("product page", () => {
  test("a card leads to a product with one h1, a price, ingredients and a shop link", async ({ page, problems }) => {
    await page.goto("/products");
    const card = page.locator("a.product-card").first();
    const name = (await card.locator("h3").innerText()).trim();
    await card.click();
    await expect(page).toHaveURL(/\/products\/.+/);
    await expect(page.locator("h1")).toHaveCount(1);
    await expect(page.getByRole("heading", { level: 1 })).toContainText(name.slice(0, 20));
    await expect(page.getByText("₹").first()).toBeVisible();
    const buy = page.getByRole("link", { name: /^Buy on / }).first();
    if (await buy.count()) {
      await expect(buy).toHaveAttribute("href", /^https:\/\//);
      await expect(buy).toHaveAttribute("target", "_blank");
      await expect(buy).toHaveAttribute("rel", /noopener/);
    }
    await page.waitForLoadState("networkidle");
    await expectClean(page, problems);
  });

  test("an ingredient link in the product table opens the ingredient page", async ({ page, request }) => {
    const list = await (await request.get("/api/products?page_size=100")).json();
    const full = list.items.find((p: { has_full_list: boolean }) => p.has_full_list);
    await page.goto(`/products/${encodeURIComponent(full.id)}`);
    const link = page.locator("table a[href^='/ingredients/']").first();
    await expect(link).toBeVisible();
    const name = (await link.innerText()).trim();
    await link.click();
    await expect(page).toHaveURL(/\/ingredients\/.+/);
    await expect(page.getByRole("heading", { level: 1 })).toContainText(name);
  });
});

test.describe("ingredient dictionary", () => {
  test("search, open an ingredient, see its products", async ({ page, problems }) => {
    await page.goto("/ingredients");
    await expect(page.locator("h1")).toHaveCount(1);
    await page.getByRole("searchbox").fill("niacinamide");
    const row = page.getByRole("link", { name: /niacinamide/i }).first();
    await expect(row).toBeVisible();
    await row.click();
    await expect(page).toHaveURL(/\/ingredients\/niacinamide/);
    await expect(page.getByRole("heading", { level: 1, name: /niacinamide/i })).toBeVisible();
    await expect(page.getByRole("link", { name: /See all/ })).toHaveAttribute("href", /\/products\?q=/);
    await page.waitForLoadState("networkidle");
    await expectClean(page, problems);
  });

  test("an ingredient page links to products that use it", async ({ page }) => {
    await page.goto("/ingredients/niacinamide");
    await expect(page.locator("a.product-card").first()).toBeVisible();
  });
});
