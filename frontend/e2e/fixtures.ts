import { expect, test as base } from "@playwright/test";
import type { Page } from "@playwright/test";

// 1x1 transparent PNG, so product photos from the store CDN never need the internet.
const PIXEL = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=",
  "base64",
);

export interface Problems { console: string[]; csp: string[]; failedRequests: string[] }

/** Collects console errors, uncaught page errors, CSP violations and failed same-origin requests. */
async function watch(page: Page): Promise<Problems> {
  const problems: Problems = { console: [], csp: [], failedRequests: [] };
  await page.route("https://cdn.shopify.com/**", (route) =>
    route.fulfill({ status: 200, contentType: "image/png", body: PIXEL }));
  await page.addInitScript(() => {
    const w = window as unknown as { __csp: string[] };
    w.__csp = [];
    document.addEventListener("securitypolicyviolation", (e) => {
      w.__csp.push(`${e.violatedDirective} blocked ${e.blockedURI}`);
    });
  });
  page.on("console", (msg) => {
    if (msg.type() !== "error") return;
    problems.console.push(msg.text());
    if (/content security policy/i.test(msg.text())) problems.csp.push(msg.text());
  });
  page.on("pageerror", (err) => problems.console.push(`pageerror: ${err.message}`));
  page.on("response", (res) => {
    if (res.status() >= 500) problems.failedRequests.push(`${res.status()} ${res.url()}`);
  });
  return problems;
}

export async function cspViolations(page: Page): Promise<string[]> {
  return page.evaluate(() => (window as unknown as { __csp?: string[] }).__csp ?? []);
}

export const test = base.extend<{ problems: Problems }>({
  problems: async ({ page }, provide) => {
    await provide(await watch(page));
  },
});

/** Fails the test if the page logged errors, broke the CSP or got a 5xx from our own server. */
export async function expectClean(page: Page, problems: Problems): Promise<void> {
  expect(await cspViolations(page), "CSP violations").toEqual([]);
  expect(problems.console, "console errors").toEqual([]);
  expect(problems.csp, "CSP console messages").toEqual([]);
  expect(problems.failedRequests, "5xx responses").toEqual([]);
}

export { expect };
