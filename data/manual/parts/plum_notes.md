# Plum (plumgoodness.com) - notes
- robots.txt: `User-agent: *` Allow: / (product pages allowed). The robots file also asks agents to use the UCP/MCP interfaces for shopping actions; this run only read product pages and took no shopping actions.
- Full list is in the product page's Ingredients section, usually a single text block starting with `Aqua,` (or `Ricinus`/`Polybutene` for balms). Read it from the page text of that block; `find`/`read_page` cut it at ~100 chars.
- Some products show "The product is currently unavailable, please get back later" (logged page_error, no list). Some URLs 404 or redirect to the home page (logged page_error).

Progress 2026-11-28 Plum: found 12, image_only 0, not_found 0, page_error 5, blocked 0, out_of_scope 0, left 0 (17 of 17 done).
2026-11-29 merge_chrome_parts: added 0 lists, 0 log rows | total lists 286, logged 478, left 0 | left per brand: none | status: found 286, page_error 50, not_found 142 | duplicates: none | short lists (check by eye): squalane-100 (Minimalist)
