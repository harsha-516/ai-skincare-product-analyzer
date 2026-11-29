import { expect, expectClean, test } from "./fixtures";

// Every page of the app, loaded cold from the server (so the SPA fallback is exercised too).
test.describe("every route", () => {
  let productId = "";
  let ingredientKey = "";

  test.beforeAll(async ({ request }) => {
    const products = await (await request.get("/api/products?page_size=1")).json();
    productId = products.items[0].id;
    const ingredients = await (await request.get("/api/ingredients?limit=1")).json();
    ingredientKey = ingredients.items[0].key;
  });

  const paths = (): [string, string][] => [
    ["home", "/"],
    ["analyze", "/analyze"],
    ["products", "/products"],
    ["product", `/products/${encodeURIComponent(productId)}`],
    ["ingredients", "/ingredients"],
    ["ingredient", `/ingredients/${encodeURIComponent(ingredientKey)}`],
    ["not found", "/this-page-does-not-exist"],
  ];

  for (const name of ["home", "analyze", "products", "product", "ingredients", "ingredient", "not found"]) {
    test(`${name} loads with one h1, no console errors and no CSP violations`, async ({ page, problems }) => {
      const [, path] = paths().find(([n]) => n === name) as [string, string];
      const response = await page.goto(path);
      expect(response?.status()).toBe(200);
      await expect(page.locator("h1")).toHaveCount(1);
      await expect(page.locator("h1")).toBeVisible();
      await expect(page.locator("header")).toBeVisible();
      await expect(page.locator("footer")).toBeVisible();
      await expect.poll(() => page.title()).not.toBe("");
      // Let data requests, images and lazy chunks settle before checking for errors.
      await page.waitForLoadState("networkidle");
      await expectClean(page, problems);
    });
  }

  test("the not-found page says so and links home", async ({ page }) => {
    await page.goto("/nope/deeper");
    await expect(page.getByRole("heading", { level: 1, name: "Page not found" })).toBeVisible();
    await page.getByRole("link", { name: "Back to the home page" }).click();
    await expect(page).toHaveURL("/");
  });

  test("an unknown product and an unknown ingredient show their own not-found state", async ({ page }) => {
    await page.goto("/products/no-such-product");
    await expect(page.getByRole("heading", { level: 1, name: "Product not found" })).toBeVisible();
    await page.goto("/ingredients/no-such-ingredient");
    await expect(page.getByRole("heading", { level: 1, name: "Ingredient not found" })).toBeVisible();
  });

  test("the API docs link on the footer reaches the docs", async ({ page, request }) => {
    await page.goto("/");
    await expect(page.getByRole("link", { name: "Developer API" })).toHaveAttribute("href", "/api/docs");
    expect((await request.get("/api/docs")).status()).toBe(200);
  });
});

test.describe("old .html URLs", () => {
  const redirects: [string, RegExp][] = [
    ["/index.html", /\/$/],
    ["/analyze.html", /\/analyze$/],
    ["/products.html", /\/products$/],
    ["/ingredients.html", /\/ingredients$/],
    ["/products.html?concern=acne&page=2", /\/products\?concern=acne&page=2$/],
    ["/product.html?id=abc", /\/products\/abc$/],
    ["/ingredient.html?key=niacinamide", /\/ingredients\/niacinamide$/],
    ["/product.html", /\/products$/],
    ["/ingredient.html", /\/ingredients$/],
  ];
  for (const [from, to] of redirects) {
    test(`${from} redirects`, async ({ page }) => {
      await page.goto(from);
      await expect(page).toHaveURL(to);
      await expect(page.locator("h1").first()).toBeVisible();
    });
  }
});
