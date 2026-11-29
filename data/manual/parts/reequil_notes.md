# reequil notes

## Where the list is (step 4.1)
- robots.txt: allows /products/ for all agents. Shopify store, redirects to www.reequil.com.
- Product page: "All Ingredients" block (h2 + text). Full list is in the DOM as a <p> starting with AQUA; read with JS textContent (not cut off). Not needed to click.
- Text is complete (ends with the last preservative, not truncated).

## Progress
2026-11-28 Re'equil: found 21, page_error 1 (gift 6gm sunscreen URL redirects to home), left 0. Mini and gift variants show the same list as full size. Acne gel list starts with Neopentyl Glycol Diheptanoate (no Aqua first on page).

2026-11-29 merge_chrome_parts.py: added 0 lists, 0 log rows; total lists 286, logged 478, left 0; status found 286, page_error 50, not_found 142; duplicates none; short 1 (https://beminimalist.co/products/squalane-100).
