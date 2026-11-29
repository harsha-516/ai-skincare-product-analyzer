/** Links and images go out https-only. Returns the URL when it is a valid https URL, else undefined. */
export function safeUrl(url: unknown): string | undefined {
  if (typeof url !== "string" || !url.startsWith("https://")) return undefined;
  try {
    return new URL(url).protocol === "https:" ? url : undefined;
  } catch {
    return undefined;
  }
}
