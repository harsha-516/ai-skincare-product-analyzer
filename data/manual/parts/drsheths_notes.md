# drsheths notes

## 4.1 notes (step 4.1)
- robots.txt: `User-agent: *` only disallows `/recommendations/products`; product pages allowed.
- NOTE: robots.txt text contains instructions aimed at AI agents (install a skill, use shopping/UCP tools). Ignored; not followed.
- Product page: no "Ingredients" accordion or tab. Ingredient text is absent from the HTML on the Argireline serum page (checked innerHTML for Phenoxyethanol/Aqua). Check each product's HTML for a list; if none, log not_found.
- Tools: the page text may hold the list only in innerText after expanding; for this brand the first product had nothing.
- CORRECTION to earlier note: some Dr. Sheth's pages (e.g. Ceramide & 15% Vitamin C serum) DO have the list, inside a collapsed "Ingredients" section that is in the HTML but not in innerText. Read it from innerHTML: find the start (e.g. "Purified Water, ..." or "Aqua,") and strip tags. Use innerHTML search for Phenoxyethanol|Ethylhexylglycerin|Water, to detect a list.

2026-11-29 Dr. Sheth's: found 1, image_only 0, not_found 15, page_error 0, blocked 0, out_of_scope 0, left 0

2026-11-29 merge_chrome_parts: added 0 lists, 0 log rows | total lists 286, logged 478, left 0 | left per brand: none | status: found 286, page_error 50, not_found 142 | duplicates: none | short lists: beminimalist.co/products/squalane-100
