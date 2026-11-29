import { expect, expectClean, test } from "./fixtures";

// A real profile through the five-step wizard to the results, checking that the rules the
// user set are what the server was asked for and what came back respects them.
test("oily, sensitive skin: wizard to results, with avoid rules honoured", async ({ page, problems }) => {
  await page.goto("/analyze");
  await expect(page.getByRole("heading", { level: 1, name: "Let's find what suits you" })).toBeVisible();

  // Step 1: skin
  await page.locator("label.option").filter({ hasText: /^Oily/ }).click();
  await page.locator("label.option").filter({ hasText: /^Highly sensitive/ }).click();
  await page.getByRole("button", { name: /^Continue/ }).click();

  // Step 2: concerns (up to four)
  await expect(page.getByRole("heading", { name: "What bothers you most?" })).toBeVisible();
  await page.locator("label.option").filter({ hasText: /^Breakouts/ }).click();
  await page.locator("label.option").filter({ hasText: /^Oiliness/ }).click();
  await expect(page.locator("#concern-count")).toHaveText("2 of 4 selected");
  await page.getByRole("button", { name: /^Continue/ }).click();

  // Step 3: product type and budget
  await expect(page.getByRole("heading", { name: "What are you shopping for?" })).toBeVisible();
  await page.locator("#bmax").fill("1500");
  await page.getByRole("button", { name: /^Continue/ }).click();

  // Step 4: "highly sensitive" pre-ticked the usual irritants; add a specific ingredient to avoid
  await expect(page.getByRole("heading", { name: "Ingredients" })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /^Fragrance/ }).first()).toBeChecked();
  const avoid = page.locator("#avoid-input");
  await avoid.fill("linalool");
  await page.getByRole("option", { name: /Linalool/i }).first().click();
  await page.getByRole("button", { name: /^Continue/ }).click();

  // Step 5: photo is optional; submit without one
  await expect(page.getByRole("heading", { name: "AI skin scan" })).toBeVisible();
  const recommend = page.waitForResponse((r) => r.url().endsWith("/api/recommend") && r.request().method() === "POST");
  await page.getByRole("button", { name: /^See my results/ }).click();
  const res = await recommend;
  expect(res.status()).toBe(200);

  const sent = res.request().postDataJSON();
  expect(sent).toMatchObject({ skin_type: "oily", sensitivity: "high", budget_max: 1500 });
  expect(sent.concerns).toEqual(expect.arrayContaining(["acne", "oiliness"]));
  expect(sent.avoid_families).toEqual(expect.arrayContaining(["fragrance", "essential_oils", "drying_alcohol"]));
  expect(sent.avoid_ingredients).toContain("linalool");

  const body = await res.json();
  expect(body.results.length).toBeGreaterThan(0);
  for (const r of body.results) {
    expect(r.product.has_full_list, `${r.product.name} must have a full list when rules are set`).toBe(true);
    expect(r.product.families).not.toContain("fragrance");
    expect(r.product.effective_price).toBeLessThanOrEqual(1500);
  }

  await expect(page.getByRole("heading", { name: /products fit your rules/ })).toBeVisible();
  const cards = page.locator("#result-list article");
  await expect(cards).toHaveCount(5);
  await expect(cards.first().getByRole("link", { name: "View details" })).toBeVisible();
  await expect(page.getByText("From 500 products to your shortlist").or(page.getByText(/^From \d+ products to your shortlist/))).toBeVisible();

  // more matches, then back to the answers (which were kept)
  await page.getByRole("button", { name: "Show 5 more matches" }).click();
  await expect(cards).toHaveCount(10);
  await page.getByRole("button", { name: "Edit answers" }).click();
  await expect(page.getByRole("radio", { name: /^Oily/ })).toBeChecked();

  await expectClean(page, problems);
});

test("a result card opens its product page", async ({ page }) => {
  await page.goto("/analyze");
  await page.locator("label.option").filter({ hasText: /^Normal/ }).click();
  await page.getByRole("button", { name: /^Continue/ }).click();
  await page.getByRole("button", { name: /^Continue/ }).click();
  await page.getByRole("button", { name: /^Continue/ }).click();
  await page.getByRole("button", { name: /^Continue/ }).click();
  await page.getByRole("button", { name: /^See my results/ }).click();
  const first = page.locator("#result-list article").first();
  await expect(first).toBeVisible();
  await first.getByRole("link", { name: "View details" }).click();
  await expect(page).toHaveURL(/\/products\/.+/);
  await expect(page.locator("h1")).toHaveCount(1);
});

test("the first step needs a skin type", async ({ page }) => {
  await page.goto("/analyze");
  await page.getByRole("button", { name: /^Continue/ }).click();
  await expect(page.getByRole("alert").filter({ hasText: /skin type/i })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Your skin" })).toBeVisible();
});

test("answers survive a reload and the photo step never uploads a photo", async ({ page }) => {
  const uploads: string[] = [];
  page.on("request", (r) => {
    if (r.method() === "POST" && !r.url().endsWith("/api/recommend")) uploads.push(r.url());
  });
  await page.goto("/analyze");
  await page.locator("label.option").filter({ hasText: /^Dry(?!ness|ing)/ }).click();
  await page.getByRole("button", { name: /^Continue/ }).click();
  await page.reload();
  await expect(page.getByRole("radio", { name: /^Dry/ })).toBeChecked();
  expect(uploads).toEqual([]);
});
