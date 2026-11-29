# bareanatomy notes

## Status (2026-11-28) - stopped, waiting for user
- robots.txt (bareanatomy.com): allows all; no Disallow for /products/.
- Every bareanatomy.com product URL tried (hyaluronic serum, retinol night cream, 10% vitamin C serum) redirects to innovist.com.
- Hyaluronic serum: lands on innovist.com home (= page_error rule).
- Retinol night cream: lands on innovist.com/products/retinol-night-cream, titled "Chemist at Play" (another brand's storefront). Not logged: unclear whether this counts as the brand's own page.
- No rows written to bareanatomy_log.csv or bareanatomy_ingredients.csv yet.

2026-11-29 bareanatomy: stopped, brand retired (commit 9f64c32), no rows in todo_ingredients.csv, 0 products collected. Pages redirect to innovist.com.
2026-11-29 merge_chrome_parts.py: added 0 lists, 0 log rows; total lists 286, logged 478, left 0; status found 286, page_error 50, not_found 142; duplicates none; short 1 (https://beminimalist.co/products/squalane-100).
