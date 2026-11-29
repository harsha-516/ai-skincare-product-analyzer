# Deconstruct (thedeconstruct.in) - notes
- robots.txt: `User-agent: *` Allow: / (product pages allowed).
- Full list is in a closed `<details>` block titled "PRODUCT INGREDIENTS", under the description. The text is in the DOM when collapsed: `find`/`read_page` cut it at ~100 chars, so the full text was read from the block's text content in the page.
- Some URLs 404 (logged page_error). A "2 in 1" moisturiser + SPF product shows two lists in one block (moisturiser and gel sunscreen): logged not_found, unclear which list applies.

Progress 2026-11-28 Deconstruct: found 28, image_only 0, not_found 1, page_error 2, blocked 0, out_of_scope 0, left 0 (31 of 31 done).
2026-11-29 merge_chrome_parts: added 0 lists, 0 log rows | total lists 286, logged 478, left 0 | left per brand: none | status: found 286, page_error 50, not_found 142 | duplicates: none | short lists (check by eye): squalane-100 (Minimalist)
